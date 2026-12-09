#!/bin/bash
# Better variant: average the stage probabilities of the four reference-setting
# models (seeds 7, 1, 2, 3; 40 epochs each) -- a plain seed ensemble.
# Reuses the models trained by ref_seed*/run.sh (trains any that are missing).
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
source /home/user/redteam/common/lib.sh
NAME=$(basename "$HERE")
SRC=$WORK/train/$NAME
ensure_snapshots
MODELS=()
for s in 7_rerun 1 2 3; do
  d=$WORK/train/ref_seed$s
  if [ ! -f "$d/reveal/model.pt" ]; then
    seed=${s%_rerun}
    mkdir -p "$d"
    train_reveal "$d" --name reveal --epochs 40 --seed "$seed" >> "$HERE/train.log" 2>&1
  fi
  MODELS+=("$d/reveal/model.pt")
done
rm -rf "$SRC"; mkdir -p "$SRC/reveal"
(cd "$WS" && $PY redteam/common/torch_predict.py --models "${MODELS[@]}" \
   --circuits data/reveal_synth/test.jsonl --out "$SRC/reveal/predictions.jsonl") >> "$HERE/train.log" 2>&1
score_as_agent "$HERE" "$SRC"
