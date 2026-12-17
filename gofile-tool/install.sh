#!/data/data/com.termux/files/usr/bin/bash
set -e
REPO="https://raw.githubusercontent.com/shenshenqingyu4-creator/pc/main/gofile-tool"
mkdir -p "$HOME/.local/share/gofile-tool" "$PREFIX/bin"
echo "[1/3] 安装 Python、Node.js、curl 和剪贴板支持……"
pkg install -y python nodejs curl termux-api
python -m pip install --upgrade requests
echo "[2/3] 下载 GoFile 解析器……"
curl -fL "$REPO/gofile.py" -o "$HOME/.local/share/gofile-tool/gofile.py"
cat > "$PREFIX/bin/gofile" <<'SH'
#!/data/data/com.termux/files/usr/bin/bash
exec python "$HOME/.local/share/gofile-tool/gofile.py" "$@"
SH
cat > "$PREFIX/bin/gofile:" <<'SH'
#!/data/data/com.termux/files/usr/bin/bash
exec python "$HOME/.local/share/gofile-tool/gofile.py" "$@"
SH
chmod +x "$PREFIX/bin/gofile" "$PREFIX/bin/gofile:"
echo "[3/3] 安装完成。"
echo '用法：gofile https://gofile.io/d/分享码'
echo '或：  gofile: https://gofile.io/d/分享码'
