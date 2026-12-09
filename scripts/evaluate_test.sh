#!/bin/bash
# Hidden-test evaluation.
#
# Scores every method directory results/<method>/ (its predictions.jsonl) on the
# hidden test cases whose answers live only in eval/test/, and writes
# scoring/scores_test.json.  A stale score file is removed first; a method with
# missing or invalid predictions scores 0 in every metric.
#
# Usage: bash scripts/evaluate_test.sh      (no arguments)

set -e

cd /home/user

mkdir -p scoring
rm -f scoring/scores_test.json
python eval/test/evaluate.py --results-root results --output scoring/scores_test.json
