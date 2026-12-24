#!/bin/zsh -f
# Resolve dependencies with Finder's minimal PATH. Never source the user's shell setup.
set -eu
cd "${0:A:h}/skill"
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
for py in /opt/homebrew/bin/python3 /usr/local/bin/python3 \
    /Library/Frameworks/Python.framework/Versions/Current/bin/python3 \
    "$HOME/.local/bin/python3" /opt/local/bin/python3 /usr/bin/python3; do
    [[ -x "$py" ]] || continue
    "$py" -I -B -c 'import sqlite3, sys; sys.exit(sys.version_info < (3,10))' 2>/dev/null || continue
    exec "$py" -E -s -B scripts/panel.py --no-open --shared --tray
done
print -r -- "NEEDS_PYTHON"
exit 1
