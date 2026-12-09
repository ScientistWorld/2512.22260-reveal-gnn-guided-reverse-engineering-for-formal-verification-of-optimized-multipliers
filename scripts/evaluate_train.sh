#!/bin/bash
# Visible development-slice evaluation.
#
# Scores every method directory results/<method>/ (its predictions.jsonl) on the
# public development cases and writes scoring/scores_train.json.  Missing or
# invalid predictions score 0 in every metric.  Never imports from method/.
#
# Usage: bash scripts/evaluate_train.sh

set -e

cd /home/user

mkdir -p scoring
rm -f scoring/scores_train.json
python eval/train/evaluate.py --results-root results --output scoring/scores_train.json
