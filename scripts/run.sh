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

export EPOCHS="${EPOCHS:-10}"
export ABLATION_EPOCHS="${ABLATION_EPOCHS:-3}"
export HIDDEN="${HIDDEN:-32}"
export TRAIN_WIDTHS="${TRAIN_WIDTHS:-8,10}"
export TEST_WIDTHS="${TEST_WIDTHS:-12}"
export OPTIMIZATIONS="${OPTIMIZATIONS:-dc2}"

bash scripts/reproduce.sh
python validate.py --compare
