# GoFile Link Helper for Termux

Termux command-line resolver for public GoFile shares. It creates a guest account, computes the current website token with GoFile's published WT script, and reads the official contents API.

## Install

```sh
curl -fsSL https://raw.githubusercontent.com/shenshenqingyu4-creator/pc/main/gofile-tool/install.sh | bash
```

## Use

```sh
gofile https://gofile.io/d/SHARE_CODE
gofile: https://gofile.io/d/SHARE_CODE
```

The resolver recursively walks nested folders and follows folder pagination instead of reading only the first page. It displays each file's relative folder path and size. Choose a file number to copy its direct link, or enter `a` to copy all discovered direct links (one per line).

Requires Termux and the separate Termux:API Android app for clipboard access. If clipboard access is unavailable, links are printed for manual copying.

This tool resolves public GoFile content through the official guest-account and contents API flow. It does not bypass Premium checks, passwords, private-share restrictions, or rate limits.
