#!/bin/bash
# Run the paper's proposed method.
#
# This script trains/runs the paper's method using code in method/.
#
# Usage:
#   bash scripts/method.sh

set -e

cd /home/user

EPOCHS="${EPOCHS:-12}"
python -m method.train \
  --name reveal \
  --epochs "$EPOCHS" \
  --hidden "${HIDDEN:-48}" \
  --train-widths "${TRAIN_WIDTHS:-8,10,12,14}" \
  --test-widths "${TEST_WIDTHS:-16,24}" \
  --optimizations "${OPTIMIZATIONS:-dc2,resyn3}" \
  --results-dir results
if [ "${EVALUATE_AFTER_RUN:-1}" = "1" ]; then
  bash scripts/evaluate.sh results
fi
