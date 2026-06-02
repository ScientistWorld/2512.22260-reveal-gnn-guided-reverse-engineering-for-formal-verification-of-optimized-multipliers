#!/bin/bash
# Example job script submitted via the end-of-turn YAML block.
#
# This runs inside the compute container with:
#   - Your workspace mounted at /home/user
#   - GPU(s) available
#   - No internet access
#
# Make sure all data, code, and dependencies are already in the
# workspace or baked into the container before submitting.

set -e

cd /home/user

rm -rf tmp/results_candidate tmp/reveal_synth_candidate
python -m method.train \
  --data-dir tmp/reveal_synth_candidate \
  --results-dir tmp/results_candidate \
  --name reveal \
  --epochs "${EPOCHS:-80}" \
  --hidden "${HIDDEN:-64}" \
  --train-widths "${TRAIN_WIDTHS:-8,10,12}" \
  --test-widths "${TEST_WIDTHS:-14,16}" \
  --optimizations "${OPTIMIZATIONS:-dc2,resyn3}"

python eval/evaluate.py --results-root tmp/results_candidate --output tmp/scores_candidate.json
bash scripts/evaluate.sh results
python validate.py --compare
