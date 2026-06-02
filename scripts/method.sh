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
python -m method.train --name reveal --epochs "$EPOCHS" --results-dir results
if [ "${EVALUATE_AFTER_RUN:-1}" = "1" ]; then
  bash scripts/evaluate.sh results
fi
