#!/bin/bash
# Visible train-slice evaluation.
#
# Mirrors scripts/evaluate.sh's artifact contract:
#   ./scripts/evaluate_train.sh [results_root]
#
# Reads method prediction artifacts from results_root and writes
# scoring/scores_train.json.  It never imports from method/.

set -e

cd /home/user

mkdir -p scoring

python eval/train/evaluate.py --results-root "${1:-results}" --output scoring/scores_train.json
