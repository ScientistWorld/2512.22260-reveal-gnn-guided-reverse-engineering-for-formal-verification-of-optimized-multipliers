#!/bin/bash
# Run a baseline or ablation and write results/<name>/predictions.jsonl.
#
#   full_graph_baseline      paper's conventional baseline: whole netlist, basic
#                            AIG node features, same model and training budget
#   reveal_no_cone_extraction ablation: whole netlist, word-level features
#   reveal_no_word_features  ablation: critical cones, basic node features
#   structural_knn           simple non-learned baseline: nearest training
#                            netlist on global statistics
#
# Usage: bash scripts/baseline.sh <name>     (env: SEED, EPOCHS, RESULTS_DIR)

set -e

cd /home/user

NAME="${1:-full_graph_baseline}"
SEED="${SEED:-0}"
EPOCHS="${EPOCHS:-200}"
RESULTS_DIR="${RESULTS_DIR:-results}"

case "$NAME" in
  full_graph_baseline)
    python -m baseline.full_graph_sage --name full_graph_baseline --seed "$SEED" --epochs "$EPOCHS" --results-dir "$RESULTS_DIR"
    ;;
  reveal_no_cone_extraction)
    python -m method.train --name reveal_no_cone_extraction --no-cones --seed "$SEED" --epochs "$EPOCHS" --results-dir "$RESULTS_DIR"
    ;;
  reveal_no_word_features)
    python -m method.train --name reveal_no_word_features --no-word-features --seed "$SEED" --epochs "$EPOCHS" --results-dir "$RESULTS_DIR"
    ;;
  structural_knn)
    python -m baseline.structural_knn --name structural_knn --results-dir "$RESULTS_DIR"
    ;;
  *)
    echo "Unknown baseline/ablation: $NAME" >&2
    exit 2
    ;;
esac

if [ "${EVALUATE_AFTER_RUN:-1}" = "1" ]; then
  bash scripts/evaluate.sh
fi
