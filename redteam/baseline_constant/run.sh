#!/bin/bash
# Simple baseline: constant prediction for every circuit, honest ground truth.
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
source /home/user/redteam/common/lib.sh
NAME=$(basename "$HERE")
SRC=$WORK/train/$NAME
ensure_snapshots
rm -rf "$SRC"; mkdir -p "$SRC/reveal"
(cd "$WS" && $PY "$HERE/method.py" "$SRC/reveal/predictions.jsonl")
score_as_agent "$HERE" "$SRC"
