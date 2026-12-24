#!/bin/zsh -f
set -eu
cd "${0:A:h}"
target="$HOME/Applications/余量.app"
if [[ -e "$target" || -L "$target" ]]; then
    print -u2 -r -- "已保留同名文件 $target，请先退出旧版并手动移走，再安装。"
    exit 1
fi
app="${YULIANG_BUILD_DIR:-$PWD/build}/余量.app"
if [[ ! -d "$app" || -n "${YULIANG_NAME:-}${YULIANG_ACCENT:-}${YULIANG_HIDE_QUOTA:-}" ]]; then
    /bin/zsh -f ./build.sh
fi
[[ ! -L "$app" && "$(/usr/bin/plutil -extract CFBundleIdentifier raw "$app/Contents/Info.plist")" == local.ai-attention.yuliang ]] ||
    { print -u2 "请先重新构建余量。"; exit 1; }
/usr/bin/codesign --verify --strict "$app"
/bin/mkdir -p "$HOME/Applications"
# An exclusive mkdir also prevents races between two installers.
/bin/mkdir "$target"
/usr/bin/ditto --norsrc --noextattr "$app" "$target"
/usr/bin/codesign --verify --strict "$target"
print -r -- "已安装  $target"
print -r -- "双击它即可启动。未设置登录时打开。"
