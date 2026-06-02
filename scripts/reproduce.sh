#!/bin/bash
# Reproduce the paper's results end-to-end.
#
# This script runs inside the compute container and should call
# scripts/baseline.sh and scripts/method.sh to run baselines and
# the paper's method, each of which calls scripts/evaluate.sh.
#
# Assumes:
#   - Container is built (environment/container.sif)
#   - Data and models are downloaded (via scripts/download.sh)
#   - Working directory is /home/user
#
# This is the "gold standard" reproduction — 
# You do not need to run this, but keep this in good shape
# so other agents can easily run a full loop of reproduction and get the paper's numbers.

set -e

cd /home/user

rm -rf results
rm -rf data/reveal_synth
SCORES_BACKUP=""
if [ -f scoring/scores.json ]; then
  SCORES_BACKUP="$(mktemp scoring/scores.json.previous.XXXXXX)"
  cp scoring/scores.json "$SCORES_BACKUP"
fi
restore_scores_on_failure() {
  status=$?
  if [ "$status" -ne 0 ] && [ -n "$SCORES_BACKUP" ] && [ -f "$SCORES_BACKUP" ]; then
    cp "$SCORES_BACKUP" scoring/scores.json
  fi
  if [ -n "$SCORES_BACKUP" ]; then
    rm -f "$SCORES_BACKUP"
  fi
  exit "$status"
}
trap restore_scores_on_failure EXIT
rm -f scoring/scores.json
export EVALUATE_AFTER_RUN=0

EPOCHS="${EPOCHS:-12}" bash scripts/method.sh
EPOCHS="${ABLATION_EPOCHS:-8}" bash scripts/baseline.sh baseline_full_graph
EPOCHS="${ABLATION_EPOCHS:-8}" bash scripts/baseline.sh reveal_no_cone
EPOCHS="${ABLATION_EPOCHS:-8}" bash scripts/baseline.sh reveal_no_word_features
bash scripts/evaluate.sh results
rm -f "$SCORES_BACKUP"
SCORES_BACKUP=""
