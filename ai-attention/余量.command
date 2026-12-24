#!/bin/zsh -f
set -eu
cd "${0:A:h}"
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
# Match the app's Finder search order. Skip Apple's shim without developer tools.
for py in /opt/homebrew/bin/python3 /usr/local/bin/python3 \
    /Library/Frameworks/Python.framework/Versions/Current/bin/python3 \
    "$HOME/.local/bin/python3" /opt/local/bin/python3 /usr/bin/python3; do
    [[ -f "$py" && -x "$py" ]] || continue
    if [[ "$py" == /usr/bin/python3 ]]; then
        /usr/bin/xcode-select -p >/dev/null 2>&1 || continue
    fi
    "$py" -I -S -B -c 'import sqlite3, sys; sys.exit(sys.version_info < (3,10))' >/dev/null 2>&1 || continue
    exec "$py" -E -s -B scripts/launch.py "$@"
done
print -u2 -r -- '余量没有找到带 sqlite3 的 Python 3.10 或更新版本。'
print -u2 -r -- '请确认已安装适用于 Mac 的 Python 3.10+，并且访达也能找到它。只在终端虚拟环境里可用时，双击可能无法启动。'
print -u2 -r -- '如果已有 Python 3.9+，可在 Skill 目录运行 python3 -I -B scripts/doctor.py 查看缺项。'
if [[ -t 0 && -t 2 ]]; then
    read -r '?按回车键关闭。' || true
fi
exit 1
