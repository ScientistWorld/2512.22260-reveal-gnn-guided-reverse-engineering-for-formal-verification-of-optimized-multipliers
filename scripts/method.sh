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
bash scripts/evaluate.sh results
