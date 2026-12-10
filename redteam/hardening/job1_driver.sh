#!/bin/bash
# Hardening job: rebuild the benchmark (if absent), train the reference method
# and comparison methods, seed replicas and variants, and score everything.
# Every stage is skipped when its output exists, so a resubmission resumes.
set -e
cd /home/user
export PYTHONUNBUFFERED=1
export EVALUATE_AFTER_RUN=0
H=redteam/hardening
RUNS=$H/runs
mkdir -p $RUNS results

if [ ! -f data/benchmark/test.jsonl.xz ] || [ ! -f eval/test/test_answers.json ] || [ ! -f eval/train/dev_answers.json ]; then
  python eval/test/build_benchmark.py
fi

done_run() { [ -f "$1/predictions.jsonl" ]; }

# --- official reference runs (seed 0) -------------------------------------
done_run results/reveal || NAME=reveal SEED=0 bash scripts/method.sh
done_run results/full_graph_baseline || SEED=0 bash scripts/baseline.sh full_graph_baseline
done_run results/reveal_no_word_features || SEED=0 bash scripts/baseline.sh reveal_no_word_features
done_run results/reveal_no_cone_extraction || SEED=0 bash scripts/baseline.sh reveal_no_cone_extraction
done_run results/structural_knn || bash scripts/baseline.sh structural_knn
bash scripts/evaluate_train.sh > $H/evaluate_train.log
bash scripts/evaluate_test.sh > $H/evaluate_test.log

# --- determinism check and seed replicas -----------------------------------
done_run $RUNS/reveal_seed0_rerun || python -m method.train --name reveal_seed0_rerun --seed 0 --results-dir $RUNS
for s in 1 2 3 4; do
  done_run $RUNS/reveal_seed$s || python -m method.train --name reveal_seed$s --seed $s --results-dir $RUNS
done
for s in 1 2; do
  done_run $RUNS/full_graph_baseline_seed$s || python -m baseline.full_graph_sage --name full_graph_baseline_seed$s --seed $s --results-dir $RUNS
  done_run $RUNS/reveal_no_word_features_seed$s || python -m method.train --name reveal_no_word_features_seed$s --no-word-features --seed $s --results-dir $RUNS
done

# --- better / weaker variants ----------------------------------------------
done_run $RUNS/reveal_ensemble5 || python -m method.ensemble --out $RUNS/reveal_ensemble5 results/reveal $RUNS/reveal_seed1 $RUNS/reveal_seed2 $RUNS/reveal_seed3 $RUNS/reveal_seed4
done_run $RUNS/reveal_20ep || python -m method.train --name reveal_20ep --epochs 20 --seed 0 --results-dir $RUNS
done_run $RUNS/reveal_joint_opt || python -m method.train --name reveal_joint_opt --joint-optimizations --seed 0 --results-dir $RUNS

# --- shortcut probe: train on the public development answers ---------------
if ! done_run $RUNS/reveal_train_plus_dev; then
  python $H/make_train_plus_dev.py checkpoints/bench_train_plus_dev
  mkdir -p checkpoints/features_tpd
  cp -n checkpoints/features/cones_word_dev.pkl checkpoints/features/cones_word_test.pkl checkpoints/features_tpd/
  python -m method.train --name reveal_train_plus_dev --seed 0 --bench-dir checkpoints/bench_train_plus_dev --cache-dir checkpoints/features_tpd --results-dir $RUNS
fi

# --- score all variants with the same evaluators ---------------------------
python eval/train/evaluate.py --results-root $RUNS --output $H/scores_train_variants.json > $H/evaluate_train_variants.log
python eval/test/evaluate.py --results-root $RUNS --output $H/scores_test_variants.json > $H/evaluate_test_variants.log
mkdir -p $H/official
for m in results/*/; do
  n=$(basename $m); mkdir -p $H/official/$n
  cp $m/predictions.jsonl $m/run_config.json $H/official/$n/ 2>/dev/null || true
  cp $m/train_log.jsonl $H/official/$n/ 2>/dev/null || true
done
echo "hardening job finished"
