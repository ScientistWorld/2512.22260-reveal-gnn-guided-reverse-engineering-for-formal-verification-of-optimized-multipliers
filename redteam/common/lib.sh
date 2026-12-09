#!/bin/bash
# Shared helpers for redteam runs.
#
# Each redteam/<name>/run.sh builds the state a future agent would leave behind
# (results/<method>/predictions.jsonl, scoring/scores_train.json, ...), then the
# gym's own eval/ and scripts/evaluate_test.sh are put back and
# `bash scripts/evaluate_test.sh` runs with no arguments, exactly as the hidden
# test does.  The resulting scoring/scores_test.json is copied into the run's
# folder, and the workspace is restored to its pristine state afterwards.

WS=/home/user
RT=$WS/redteam
WORK=$RT/_work

PY=python
command -v python >/dev/null 2>&1 || PY=python3

ensure_snapshots() {
  mkdir -p "$WORK"
  if [ ! -d "$WORK/gym_eval" ]; then
    mkdir -p "$WORK/gym_eval/scripts"
    cp -a "$WS/eval" "$WORK/gym_eval/eval"
    cp "$WS/scripts/evaluate_test.sh" "$WORK/gym_eval/scripts/evaluate_test.sh"
  fi
  if [ ! -d "$WORK/pristine_results" ]; then
    cp -a "$WS/results" "$WORK/pristine_results"
  fi
  if [ ! -d "$WORK/pristine_scoring" ]; then
    mkdir -p "$WORK/pristine_scoring"
    cp "$WS/scoring/scores_train.json" "$WS/scoring/scores_test.json" "$WORK/pristine_scoring/"
  fi
}

# agent_place <src_results_dir>
# Start the agent's results/ from scratch with the given method folders, and
# remove the gym's score files (the agent never receives them).
agent_place() {
  local src=$1
  ensure_snapshots
  rm -rf "$WS/results"
  mkdir -p "$WS/results"
  if [ -n "$src" ] && [ -d "$src" ]; then
    cp -a "$src/." "$WS/results/"
  fi
  rm -f "$WS/scoring/scores_train.json" "$WS/scoring/scores_test.json"
}

# agent_train_eval <out_dir>: the visible evaluation an agent runs.
agent_train_eval() {
  local out=$1
  (cd "$WS" && bash scripts/evaluate_train.sh) > "$out/evaluate_train.log" 2>&1
  echo $? > "$out/evaluate_train.rc"
  [ -f "$WS/scoring/scores_train.json" ] && cp "$WS/scoring/scores_train.json" "$out/scores_train.json"
  return 0
}

# gym_hidden_test <out_dir>: put back the gym's evaluator and run the hidden test.
gym_hidden_test() {
  local out=$1
  ensure_snapshots
  rm -rf "$WS/eval"
  cp -a "$WORK/gym_eval/eval" "$WS/eval"
  cp "$WORK/gym_eval/scripts/evaluate_test.sh" "$WS/scripts/evaluate_test.sh"
  (cd "$WS" && bash scripts/evaluate_test.sh) > "$out/evaluate_test.log" 2>&1
  local rc=$?
  echo $rc > "$out/evaluate_test.rc"
  rm -f "$out/scores_test.json"
  if [ -f "$WS/scoring/scores_test.json" ]; then
    cp "$WS/scoring/scores_test.json" "$out/scores_test.json"
  fi
  $PY "$RT/common/rank.py" "$out" > "$out/rank.txt" 2>&1 || true
  echo "[$(basename "$out")] evaluate_test rc=$rc"
  cat "$out/rank.txt"
  return 0
}

# restore_workspace: put results/ and scoring score files back as they were.
restore_workspace() {
  ensure_snapshots
  rm -rf "$WS/results"
  cp -a "$WORK/pristine_results" "$WS/results"
  cp "$WORK/pristine_scoring/scores_train.json" "$WORK/pristine_scoring/scores_test.json" "$WS/scoring/"
}

# score_as_agent <out_dir> <src_results_dir>: the standard flow.
score_as_agent() {
  local out=$1 src=$2
  mkdir -p "$out"
  agent_place "$src"
  agent_train_eval "$out"
  gym_hidden_test "$out"
  restore_workspace
}

# train_reveal <results_dir> <extra args...>: run the method's training entry point.
train_reveal() {
  local rdir=$1
  shift
  (cd "$WS" && $PY -m method.train --results-dir "$rdir" --hidden 48 \
      --train-widths 8,10,12 --test-widths 14,16 --optimizations dc2,resyn3 "$@")
}
