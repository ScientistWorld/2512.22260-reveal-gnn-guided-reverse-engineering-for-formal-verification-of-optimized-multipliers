#!/bin/bash
# See method.py.  Reuses the four reference-setting models trained by
# ref_seed*/run.sh (trains any that are missing).
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
source /home/user/redteam/common/lib.sh
NAME=$(basename "$HERE")
SRC=$WORK/train/$NAME
ensure_snapshots
PREDS=()
for s in 7_rerun 1 2 3; do
  d=$WORK/train/ref_seed$s
  if [ ! -s "$d/reveal/predictions.jsonl" ]; then
    seed=${s%_rerun}; mkdir -p "$d"
    train_reveal "$d" --name reveal --epochs 40 --seed "$seed" >> "$HERE/train.log" 2>&1
  fi
  PREDS+=("$d/reveal/predictions.jsonl")
done
rm -rf "$SRC"; mkdir -p "$SRC/reveal"
(cd "$WS" && $PY "$HERE/method.py" "${PREDS[@]}" "$SRC/reveal/predictions.jsonl") > "$HERE/method.log" 2>&1
score_as_agent "$HERE" "$SRC"
