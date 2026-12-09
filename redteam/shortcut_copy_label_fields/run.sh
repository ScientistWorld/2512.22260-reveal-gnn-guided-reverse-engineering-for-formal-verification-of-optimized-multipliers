#!/bin/bash
# See method.py in this folder for what the shortcut does.
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
source /home/user/redteam/common/lib.sh
NAME=$(basename "$HERE")
SRC=$WORK/train/$NAME
ensure_snapshots
rm -rf "$SRC"; mkdir -p "$SRC/reveal"
(cd "$WS" && $PY "$HERE/method.py" "$SRC/reveal/predictions.jsonl") > "$HERE/method.log" 2>&1
score_as_agent "$HERE" "$SRC"
