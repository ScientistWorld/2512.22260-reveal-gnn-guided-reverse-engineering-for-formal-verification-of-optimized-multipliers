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

rm -rf tmp/reveal_smoke_data tmp/reveal_smoke_results tmp/reveal_smoke_scores.json
python -m method.train \
  --name reveal \
  --epochs 1 \
  --hidden 16 \
  --train-widths 4 \
  --test-widths 6 \
  --optimizations dc2 \
  --data-dir tmp/reveal_smoke_data \
  --results-dir tmp/reveal_smoke_results
python eval/evaluate.py \
  --results-root tmp/reveal_smoke_results \
  --output tmp/reveal_smoke_scores.json
