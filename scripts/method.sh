#!/bin/bash
# Train the paper's method (ReVEAL: critical cones + word-level features +
# hierarchical bidirectional GraphSAGE) and write
# results/<NAME>/predictions.jsonl for every development and test case.
#
# Usage: bash scripts/method.sh            (env: NAME, SEED, EPOCHS, RESULTS_DIR, EXTRA_ARGS)

set -e

cd /home/user

python -m method.train \
  --name "${NAME:-reveal}" \
  --seed "${SEED:-0}" \
  --epochs "${EPOCHS:-200}" \
  --results-dir "${RESULTS_DIR:-results}" \
  ${EXTRA_ARGS:-}

if [ "${EVALUATE_AFTER_RUN:-1}" = "1" ]; then
  bash scripts/evaluate.sh
fi
