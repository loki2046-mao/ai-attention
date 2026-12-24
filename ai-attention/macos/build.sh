#!/bin/zsh -f
# Build on the receiving Mac. No network, package manager, installer or login registration.
set -eu
set -o pipefail
cd "${0:A:h}"
fail() { print -u2 -r -- "$1"; exit 1; }
[[ "$(/usr/bin/uname -s)" == Darwin ]] || fail "请在 Mac 上构建。"
/usr/bin/xcode-select -p >/dev/null 2>&1 || fail "需要 Xcode 15 或更新版本的命令行工具。"
hide=${YULIANG_HIDE_QUOTA:-0}
[[ "$hide" == 0 || "$hide" == 1 ]] || fail "YULIANG_HIDE_QUOTA 只能为 0 或 1。"
brand=${YULIANG_NAME:-余量}
accent=${YULIANG_ACCENT:-'#087C6A'}
[[ ${#brand} -le 12 && "$brand" != *[[:cntrl:]]* && -n "${brand//[[:space:]]/}" ]] ||
    fail "YULIANG_NAME 请用 1 到 12 个字符，不要包含换行。"
[[ "$accent" =~ '^#[0-9a-fA-F]{6}$' ]] || fail "YULIANG_ACCENT 请用 #RRGGBB 格式。"
out=${YULIANG_BUILD_DIR:-"$PWD/build"}
target="$out/余量.app"
/bin/mkdir -p "$out"
stage=$(/usr/bin/mktemp -d "$out/.compile.XXXXXXXX")
trap '/bin/rm -rf -- "$stage"' EXIT
app="$stage/余量.app"
resources="$app/Contents/Resources"
skill="$resources/skill"
bin="$app/Contents/MacOS/YuLiangTray"
plist="$app/Contents/Info.plist"
/bin/mkdir -p "${bin:h}" "$skill/scripts" "$skill/assets"

# Include only runtime inputs. Never copy a user's home directory, caches or the entire project.
for name in attention.py collect.py discover.py extra.py local_quota.py meeting.py meeting_vision.py panel.py \
            quotas.py seats.py sidebar.swift usage.py zquota.py; do
    /bin/cp -X "../scripts/$name" "$skill/scripts/"
done
/bin/cp -X ../assets/{index.html,office.png} "$skill/assets/"
/bin/cp -X launch-panel.zsh "$resources/"
/bin/cp -X Info.plist "$plist"
/usr/bin/plutil -insert TrayName -string "$brand" "$plist"
/usr/bin/plutil -insert TrayAccent -string "${accent#\#}" "$plist"
if [[ "$hide" == 1 ]]; then
    /usr/bin/plutil -insert TrayHideQuota -bool true "$plist"
else
    /usr/bin/plutil -insert TrayHideQuota -bool false "$plist"
fi
/usr/bin/plutil -lint "$plist" >/dev/null

/usr/bin/swiftc -swift-version 5 -target "$(/usr/bin/uname -m)-apple-macosx14.0" -Osize \
    Sources/{main,Brand,Menu,Canopy,Desk,Quota,Login}.swift -o "$bin"
"$bin" --export-icon "$resources/YuLiang.icns"
/usr/bin/codesign --force --sign - --timestamp=none "$app"
/usr/bin/codesign --verify --strict "$app"

# Only replace an intact earlier build of this app. Install destinations are never replaced.
if [[ -e "$target" || -L "$target" ]]; then
    [[ ! -L "$target" && "$(/usr/bin/plutil -extract CFBundleIdentifier raw "$target/Contents/Info.plist")" == local.ai-attention.yuliang ]] ||
        fail "构建位置已被其他文件占用，请另选 YULIANG_BUILD_DIR。"
    /usr/bin/codesign --verify --strict "$target" || fail "已有构建被改动，请手动移走后再构建。"
    /bin/mv "$target" "$stage/previous.app"
fi
if ! /bin/mv "$app" "$target"; then
    if [[ -d "$stage/previous.app" ]]; then
        /bin/mv "$stage/previous.app" "$target" || { trap - EXIT; fail "请从 $stage/previous.app 恢复原构建。"; }
    fi
    fail "无法写入构建位置。"
fi
print -r -- "构建完成  $target"
