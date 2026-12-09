#!/bin/bash
# Paper baseline (whole graph, basic node features) trained with the SAME 40 epochs as the method, seed 7 (the gym's baseline used only 8).
# Trains with the method's own entry point (python -m method.train), writes
# results/reveal/predictions.jsonl as the agent would, then runs the hidden test.
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
source /home/user/redteam/common/lib.sh
NAME=$(basename "$HERE")
SRC=$WORK/train/$NAME
ensure_snapshots
if [ ! -s "$SRC/reveal/predictions.jsonl" ]; then
  rm -rf "$SRC"; mkdir -p "$SRC"
  train_reveal "$SRC" --name reveal --epochs 40 --seed 7 --no-cones --no-word-features > "$HERE/train.log" 2>&1 || echo "training failed" >> "$HERE/train.log"
fi
score_as_agent "$HERE" "$SRC"
