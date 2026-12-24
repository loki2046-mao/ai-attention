#!/bin/zsh -f
set -eu
exec /bin/zsh -f "${0:A:h}/余量.command" --section room
