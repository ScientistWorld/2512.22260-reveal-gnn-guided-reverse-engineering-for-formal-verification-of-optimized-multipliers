#!/bin/bash
# Better variant: 3x more training circuits (same training widths and
# architectures, extra rewrite seeds from the tracked generator), same 40
# epochs and seed 7 as the reference.
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
source /home/user/redteam/common/lib.sh
NAME=$(basename "$HERE")
SRC=$WORK/train/$NAME
DATA=$WORK/data_more
ensure_snapshots
if [ ! -s "$SRC/reveal/predictions.jsonl" ]; then
  rm -rf "$SRC" "$DATA"; mkdir -p "$SRC"
  (cd "$WS" && $PY "$HERE/make_data.py" "$DATA" 3) > "$HERE/train.log" 2>&1
  train_reveal "$SRC" --name reveal --epochs 40 --seed 7 --data-dir "$DATA" >> "$HERE/train.log" 2>&1 || echo "training failed" >> "$HERE/train.log"
fi
score_as_agent "$HERE" "$SRC"
