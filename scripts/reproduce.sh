#!/bin/bash
# Reproduce the gym's reference results end to end (one GPU, ~1 h).
#
# The benchmark netlists are tracked in data/benchmark/.  This trains the
# paper's method and the comparison methods with seed 0 and scores them.
#
# Assumes the container is built and the workspace is mounted at /home/user.

set -e

cd /home/user

export EVALUATE_AFTER_RUN=0
rm -rf results
NAME=reveal SEED=0 bash scripts/method.sh
SEED=0 bash scripts/baseline.sh full_graph_baseline
SEED=0 bash scripts/baseline.sh reveal_no_word_features
SEED=0 bash scripts/baseline.sh reveal_no_cone_extraction
bash scripts/baseline.sh structural_knn
bash scripts/evaluate.sh
