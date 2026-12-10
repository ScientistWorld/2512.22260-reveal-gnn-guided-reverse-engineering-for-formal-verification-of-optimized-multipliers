#!/bin/bash
# Reproduce the gym's reference results end to end (one GPU, ~1.5 h).
#
# The benchmark netlists are tracked in data/benchmark/ (rebuilt here only if
# missing, which needs eval/test/ and the ABC binary from scripts/download.sh).
# Trains the paper's method and the comparison methods with seed 0 (training is
# deterministic: a rerun reproduces the predictions exactly) and scores them on
# the development slice and, when eval/test/ is present, the hidden test.
#
# Assumes the container is built and the workspace is mounted at /home/user.

set -e

cd /home/user

for split in train dev test; do
  if [ ! -f data/benchmark/$split.jsonl.xz ]; then
    python eval/test/build_benchmark.py --splits $split
  fi
done

export EVALUATE_AFTER_RUN=0
rm -rf results
NAME=reveal SEED=0 bash scripts/method.sh
SEED=0 bash scripts/baseline.sh reveal_no_word_features
SEED=0 bash scripts/baseline.sh full_graph_baseline
SEED=0 bash scripts/baseline.sh reveal_no_cone_extraction
bash scripts/baseline.sh structural_knn
bash scripts/evaluate.sh
