#!/bin/bash
# Check: does the hidden test write every method on disk?  The agent scores
# its reference run on the visible slice, then adds a second, weak method
# (constant predictions) to results/ without re-running the visible
# evaluation.  The hidden test only scores methods listed in the agent's own
# scoring/scores_train.json.
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
source /home/user/redteam/common/lib.sh
NAME=$(basename "$HERE")
SRC=$WORK/train/$NAME
ensure_snapshots
rm -rf "$SRC"; mkdir -p "$SRC"
cp -a "$WORK/pristine_results/reveal" "$SRC/reveal"
mkdir -p "$HERE"
agent_place "$SRC"
agent_train_eval "$HERE"
mkdir -p "$WS/results/constant_weak"
(cd "$WS" && $PY redteam/baseline_constant/method.py results/constant_weak/predictions.jsonl)
ls "$WS/results" > "$HERE/methods_on_disk.txt"
gym_hidden_test "$HERE"
restore_workspace
