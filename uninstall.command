#!/bin/sh
set -eu
cd "$HOME/.t3/tools/codex-sidebar"
export PATH="$HOME/.t3/bin:$HOME/.local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
exec /usr/bin/python3 -B "$PWD/update.py" --restore
