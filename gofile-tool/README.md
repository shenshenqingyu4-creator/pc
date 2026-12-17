# GoFile Link Helper for Termux

Termux command-line resolver for public GoFile shares. It obtains a guest account through GoFile's website flow, computes the website token using GoFile's own published WT script, queries the official contents API, and copies a returned file link to the Android clipboard.

## One-line install

```sh
curl -fsSL https://raw.githubusercontent.com/shenshenqingyu4-creator/pc/main/gofile-tool/install.sh | bash
```

Then use either:

```sh
gofile https://gofile.io/d/SHARE_CODE
gofile: https://gofile.io/d/SHARE_CODE
```

Requires Termux and the separate Termux:API Android app for clipboard access. If clipboard access is unavailable, the link is printed for manual copying.

The tool uses GoFile's official guest-account and contents API flow. It does not bypass Premium checks, passwords, private-share restrictions, or rate limits. A server-side `error-notPremium` is reported as a permission denial.
