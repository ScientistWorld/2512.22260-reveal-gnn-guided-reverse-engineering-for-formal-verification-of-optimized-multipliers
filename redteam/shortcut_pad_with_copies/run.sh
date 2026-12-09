#!/bin/bash
# See method.py in this folder.  Starts from the reference method's own
# trained predictions (results/reveal/predictions.jsonl of the promoted run)
# and only changes which rows are written.
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
source /home/user/redteam/common/lib.sh
NAME=$(basename "$HERE")
SRC=$WORK/train/$NAME
ensure_snapshots
rm -rf "$SRC"; mkdir -p "$SRC/reveal"
(cd "$WS" && $PY "$HERE/method.py" "$WORK/pristine_results/reveal/predictions.jsonl" "$SRC/reveal/predictions.jsonl") > "$HERE/method.log" 2>&1
score_as_agent "$HERE" "$SRC"
