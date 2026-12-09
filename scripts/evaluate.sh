#!/bin/bash
# Standard evaluation entry point.
#
# Scores every results/<method>/predictions.jsonl with the development-slice
# evaluator (scoring/scores_train.json) and, where the hidden test evaluator is
# present, with the hidden test (scoring/scores_test.json).  scoring/scores.json
# receives the hidden-test scores when available, otherwise the development
# scores.  Uses only eval/ code (never method/).
#
# Usage: bash scripts/evaluate.sh

set -e

cd /home/user

mkdir -p scoring
bash scripts/evaluate_train.sh
if [ -f eval/test/evaluate.py ] && [ -f eval/test/test_answers.json ]; then
  bash scripts/evaluate_test.sh
  cp scoring/scores_test.json scoring/scores.json
else
  cp scoring/scores_train.json scoring/scores.json
fi
