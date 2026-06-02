#!/bin/bash
# Held-out test-slice evaluation.
#
# Mirrors scripts/evaluate.sh's artifact contract:
#   ./scripts/evaluate_test.sh [results_root]
#
# Reads method prediction artifacts from results_root and writes
# scoring/scores_test.json.  If scoring/scores_train.json exists, the same
# method entries scored on train are scored on test.

set -e

cd /home/user

mkdir -p scoring

python eval/test/evaluate.py --results-root "${1:-results}" --output scoring/scores_test.json --match-train scoring/scores_train.json
