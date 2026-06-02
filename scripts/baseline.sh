#!/bin/bash
# Run a baseline method from the paper.
#
# Baselines are simple reference methods the paper compares against. 
# Implement this only if applicable, i.e. the paper has baselines.
# You do not need to implement all baselines to begin — 
# just enough to validate that the evaluation pipeline works 
# and provide a reference point. You can decide to expand more baselines later.
# Each baseline must be actually run and scored through evaluate.sh
# so the numbers are verified, not self-reported.
# You can decide what this baseline script should do yourself.
#
# Usage:
#   bash scripts/baseline.sh <name>

set -e

cd /home/user

NAME="${1:-baseline_full_graph}"
EPOCHS="${EPOCHS:-8}"

case "$NAME" in
  baseline_full_graph|full_graph_baseline)
    python -m baseline.full_graph_sage --name full_graph_baseline --epochs "$EPOCHS" --no-cones --no-word-features --hidden "${HIDDEN:-48}" --train-widths "${TRAIN_WIDTHS:-8,10,12}" --test-widths "${TEST_WIDTHS:-14,16}" --optimizations "${OPTIMIZATIONS:-dc2,resyn3}" --results-dir results
    ;;
  reveal_no_cone|reveal_no_cone_extraction)
    python -m method.train --name reveal_no_cone_extraction --epochs "$EPOCHS" --no-cones --hidden "${HIDDEN:-48}" --train-widths "${TRAIN_WIDTHS:-8,10,12}" --test-widths "${TEST_WIDTHS:-14,16}" --optimizations "${OPTIMIZATIONS:-dc2,resyn3}" --results-dir results
    ;;
  reveal_no_word_features)
    python -m method.train --name reveal_no_word_features --epochs "$EPOCHS" --no-word-features --hidden "${HIDDEN:-48}" --train-widths "${TRAIN_WIDTHS:-8,10,12}" --test-widths "${TEST_WIDTHS:-14,16}" --optimizations "${OPTIMIZATIONS:-dc2,resyn3}" --results-dir results
    ;;
  *)
    echo "Unknown baseline/ablation: $NAME" >&2
    exit 2
    ;;
esac

if [ "${EVALUATE_AFTER_RUN:-1}" = "1" ]; then
  bash scripts/evaluate.sh results
fi
