#!/usr/bin/env python3
import getpass, hashlib, json, os, re, shutil, subprocess, sys, time
from urllib.parse import urlparse
import requests

BASE = "https://api.gofile.io"
SITE = "https://gofile.io/"
UA = "Mozilla/5.0 (Linux; Android 16; Mobile) AppleWebKit/537.36 Chrome/131.0.0.0 Mobile Safari/537.36"
LANG = "en-US"
TIMEOUT = 25

def fail(msg, code=1):
    print("错误：" + msg, file=sys.stderr)
    raise SystemExit(code)

def parse_id(value):
    value = value.strip()
    if re.fullmatch(r"[A-Za-z0-9]{5,80}", value):
        return value
    if "://" not in value:
        value = "https://" + value
    u = urlparse(value)
    if u.hostname not in ("gofile.io", "www.gofile.io"):
        fail("请输入 gofile.io 分享链接。")
    m = re.search(r"/d/([A-Za-z0-9]+)", u.path)
    if not m:
        fail("链接中没有识别到分享码。")
    return m.group(1)

def website_token(session, account_token):
    page = session.get(SITE, timeout=TIMEOUT, headers={"User-Agent": UA})
    page.raise_for_status()
    m = re.search(r'<script[^>]+src=["\']([^"\']*wt[^"\']*\.js)["\']', page.text, re.I)
    candidates = []
    if m:
        from urllib.parse import urljoin
        candidates.append(urljoin(SITE, m.group(1)))
    candidates += [SITE + "dist/js/wt.obf.js", SITE + "js/wt.obf.js"]
    script = None
    for url in candidates:
        try:
            r = session.get(url, timeout=TIMEOUT, headers={"User-Agent": UA, "Referer": SITE})
            if r.ok and not r.text.lstrip().startswith("<"):
                script = r.text
                break
        except requests.RequestException:
            pass
    if not script:
        fail("无法加载 GoFile 官网的 WT 验证脚本。")
    node = shutil.which("node")
    if not node:
        fail("缺少 Node.js。请重新执行安装命令。")
    runner = r"""
const vm = require('vm');
let input='';
process.stdin.setEncoding('utf8');
process.stdin.on('data',x=>input+=x);
process.stdin.on('end',()=>{
 try {
  const o=JSON.parse(input);
  const sandbox={};
  vm.createContext(sandbox);
  const prelude = `var navigator = { userAgent: ${JSON.stringify(o.ua)}, language: ${JSON.stringify(o.lang)} };
var appdata = {};
var console = { error: function(){}, log: function(){}, warn: function(){} };
var window = { location: { hostname: "gofile.io", search: "" }, navigator: navigator };
var document = { cookie: "" };
var atob = function(s){ return Buffer.from(s, "base64").toString("binary"); };
var btoa = function(s){ return Buffer.from(s, "binary").toString("base64"); };
var crypto = require("crypto").webcrypto;
var TextEncoder = require("util").TextEncoder;
var TextDecoder = require("util").TextDecoder;`;
  sandbox.Buffer=Buffer;
  sandbox.require=require;
  vm.runInContext(prelude,sandbox,{timeout:3000});
  vm.runInContext(o.script,sandbox,{timeout:5000});
  const ok=vm.runInContext("typeof generateWT === 'function'",sandbox);
  if(!ok) throw new Error('WT generator not found');
  vm.runInContext('var __gofileRawInput = null; _sha256 = function(input){ __gofileRawInput = String(input); return "0".repeat(64); };',sandbox,{timeout:3000});
  vm.runInContext('generateWT('+JSON.stringify(o.token)+')',sandbox,{timeout:3000});
  const raw=vm.runInContext('__gofileRawInput',sandbox);
  if(typeof raw!=='string'||!raw.length) throw new Error('WT input not captured by official-compatible hook');
  process.stdout.write(raw);
 } catch(e) { process.stderr.write(String(e)); process.exit(2); }
});
"""
    p = subprocess.run([node, "-e", runner], input=json.dumps({
        "script": script, "token": account_token, "ua": UA, "lang": LANG
    }), text=True, capture_output=True, timeout=8)
    if p.returncode:
        fail("官网 WT 验证脚本执行失败：" + (p.stderr.strip() or "未知错误"))
    prefix = UA + "::" + LANG + "::" + account_token + "::"
    if not p.stdout.startswith(prefix):
        fail("GoFile WT 验证格式发生变化，工具需要更新。")
    digest = hashlib.sha256(p.stdout.encode()).hexdigest()
    return digest

def api_call(session, method, path, token=None, params=None, json_body=None):
    wt = website_token(session, token or "")
    headers = {
        "User-Agent": UA, "Accept": "application/json",
        "Origin": "https://gofile.io", "Referer": SITE,
        "X-Website-Token": wt, "X-BL": LANG,
    }
    if token:
        headers["Authorization"] = "Bearer " + token
    r = session.request(method, BASE + path, headers=headers,
                        params=params, json=json_body, timeout=TIMEOUT)
    try:
        data = r.json()
    except ValueError:
        fail("GoFile API 返回非 JSON 内容（HTTP %s）。" % r.status_code)
    status = data.get("status")
    if not r.ok or status != "ok":
        if status == "error-notPremium":
            fail("GoFile 返回 error-notPremium：服务器拒绝当前账户访问此 API。工具不会绕过会员权限。")
        if status in ("error-token", "error-wrongToken", "error-notAuthenticated"):
            fail("GoFile 账户验证失败：" + str(status))
        if status == "error-passwordRequired":
            fail("该分享需要密码。当前版本暂不支持密码分享。")
        if status == "error-passwordWrong":
            fail("分享密码错误。")
        fail("GoFile API 错误：" + str(status or r.status_code) + " " + str(data.get("message", "")))
    return data.get("data") or {}, data

def get_guest_token(session):
    data, _ = api_call(session, "POST", "/accounts")
    token = data.get("token")
    if not token:
        fail("GoFile 没有返回访客账户 Token。")
    return token

def list_files(session, token, content_id, visited=None, path=""):
    if visited is None:
        visited = set()
    if content_id in visited:
        return []
    visited.add(content_id)

    # Fetch the content once to detect a share that points directly to a file.
    data, _ = api_call(session, "GET", "/contents/" + content_id, token=token,
                       params={"page": 1, "pageSize": 1000,
                               "sortField": "name", "sortDirection": 1})
    if data.get("type") == "file":
        link = data.get("link")
        return [{"name": data.get("name") or content_id,
                 "path": path, "size": data.get("size") or 0, "link": link}] if link else []

    # Folder contents are paginated. Merge every page before walking children.
    children_by_id = {}
    page = 1
    while page <= 1000:
        params = {"contentFilter": "", "page": page, "pageSize": 1000,
                  "sortField": "name", "sortDirection": 1}
        page_data, _ = api_call(session, "GET", "/contents/" + content_id,
                                token=token, params=params)
        children = page_data.get("children") or {}
        if isinstance(children, dict):
            children_by_id.update(children)
            received = len(children)
        elif isinstance(children, list):
            for index, item in enumerate(children):
                if isinstance(item, dict):
                    children_by_id[str(item.get("id") or (str(page) + "-" + str(index)))] = item
            received = len(children)
        else:
            received = 0

        total_pages = page_data.get("totalPages", page_data.get("pages"))
        if total_pages is None and page_data.get("totalChildCount") is not None:
            size = int(page_data.get("pageSize") or 1000)
            total_pages = (int(page_data["totalChildCount"]) + size - 1) // size
        if total_pages is not None:
            if page >= int(total_pages):
                break
        elif received < int(page_data.get("pageSize") or 1000):
            break
        page += 1
    else:
        fail("文件夹分页超过 1000 页，已停止，避免静默漏掉文件。")

    result = []
    for item in children_by_id.values():
        if not isinstance(item, dict):
            continue
        name = item.get("name") or item.get("id") or "file"
        if item.get("type") == "file":
            if item.get("link"):
                result.append({"name": name, "path": path,
                               "size": item.get("size") or 0, "link": item["link"]})
        elif item.get("type") == "folder" and item.get("id") and item.get("canAccess") is not False:
            child_path = (path + "/" if path else "") + name
            result.extend(list_files(session, token, item["id"], visited, child_path))
    return result

def copy_link(link):
    cmd = shutil.which("termux-clipboard-set")
    if not cmd:
        return False
    try:
        subprocess.run([cmd], input=link, text=True, check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except Exception:
        return False

def main():
    arg = " ".join(sys.argv[1:]).strip()
    if not arg:
        arg = input("GoFile 链接：").strip()
    cid = parse_id(arg)
    s = requests.Session()
    s.headers.update({"User-Agent": UA})
    print("正在连接 GoFile 并解析分享内容……")
    token = get_guest_token(s)
    print("正在递归读取所有分页和子文件夹……")
    files = list_files(s, token, cid)
    if not files:
        fail("分享内容中没有可访问的文件。")
    print("\\n完整解析完成，共找到 %d 个文件：" % len(files))
    for i, item in enumerate(files, 1):
        full_name = (item["path"] + "/" if item["path"] else "") + item["name"]
        size = item.get("size") or 0
        print("%d. %s  [%s]" % (i, full_name, str(size) + " B" if size else "大小未知"))
    if len(files) == 1:
        selected = 0
    else:
        choice = input("\\n输入文件序号（输入 a 复制全部直链）：").strip().lower()
        if choice == "a":
            all_links = "\\n".join(item["link"] for item in files)
            if copy_link(all_links):
                print("已复制全部 %d 条直链。" % len(files))
            else:
                print(all_links)
                print("剪贴板不可用，请手动复制。")
            return
        if not choice.isdigit() or not 1 <= int(choice) <= len(files):
            fail("序号无效。")
        selected = int(choice) - 1
    name, link = files[selected]["name"], files[selected]["link"]
    print("\\n文件：" + name)
    print("直链：" + link)
    if copy_link(link):
        print("\n已复制到剪贴板，可以粘贴到 Gopeed。")
    else:
        print("\n剪贴板不可用，请手动复制上面的直链。")
        print("如未安装 Termux:API 应用，请安装后重试。")

if __name__ == "__main__":
    try:
        main()
    except requests.RequestException as e:
        fail("网络请求失败：" + str(e))
    except KeyboardInterrupt:
        print("\n已取消。")
        raise SystemExit(130)
