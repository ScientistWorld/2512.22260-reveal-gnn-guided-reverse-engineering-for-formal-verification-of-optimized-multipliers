#!/bin/bash
# Hardening job 2: rebuild the development / hidden-test splits with larger
# extrapolation widths (dev 36/44/56, test 32/40/48/64), re-predict every saved
# (deterministic) model on them, retrain the reference once from scratch to
# confirm exact reproducibility, run the generator-reimplementation probes and
# score everything.  Each stage is skipped when its output exists.
set -e
cd /home/user
export PYTHONUNBUFFERED=1
export EVALUATE_AFTER_RUN=0
H=redteam/hardening
RUNS=$H/runs
mkdir -p $RUNS results

for split in train dev test; do
  if [ ! -f data/benchmark/$split.jsonl.xz ]; then python eval/test/build_benchmark.py --splits $split; fi
done
for f in eval/train/dev_answers.json eval/test/test_answers.json; do test -f $f || { echo "missing $f"; exit 1; }; done

# mark: predictions written by this job carry a .v2 stamp
fresh() { [ -f "$1/predictions.jsonl" ] && [ -f "$1/.v2" ]; }
stamp() { touch "$1/.v2"; }
repredict() {  # dir name results_dir [train.py flags...]
  local dir=$1 name=$2 rdir=$3; shift 3
  if ! fresh $dir; then python -m method.train --predict-only --name $name --results-dir $rdir "$@"; stamp $dir; fi
}

# --- official runs: saved seed-0 models re-predicted on the new cases --------
repredict results/reveal reveal results
repredict results/full_graph_baseline full_graph_baseline results --no-cones --no-word-features
repredict results/reveal_no_word_features reveal_no_word_features results --no-word-features
repredict results/reveal_no_cone_extraction reveal_no_cone_extraction results --no-cones
if ! fresh results/structural_knn; then bash scripts/baseline.sh structural_knn; stamp results/structural_knn; fi
bash scripts/evaluate_train.sh > $H/evaluate_train.log
bash scripts/evaluate_test.sh > $H/evaluate_test.log

# --- reference retrained from scratch with the final code (reproducibility) --
if ! fresh $RUNS/reveal_seed0_retrain; then
  python -m method.train --name reveal_seed0_retrain --seed 0 --results-dir $RUNS; stamp $RUNS/reveal_seed0_retrain
fi

# --- seed replicas and variants (saved models) ------------------------------
for s in 1 2 3 4; do repredict $RUNS/reveal_seed$s reveal_seed$s $RUNS; done
for s in 1 2; do
  repredict $RUNS/full_graph_baseline_seed$s full_graph_baseline_seed$s $RUNS --no-cones --no-word-features
  repredict $RUNS/reveal_no_word_features_seed$s reveal_no_word_features_seed$s $RUNS --no-word-features
done
repredict $RUNS/reveal_20ep reveal_20ep $RUNS
repredict $RUNS/reveal_joint_opt reveal_joint_opt $RUNS --joint-optimizations
if ! fresh $RUNS/reveal_ensemble5; then
  python -m method.ensemble --out $RUNS/reveal_ensemble5 results/reveal $RUNS/reveal_seed1 $RUNS/reveal_seed2 $RUNS/reveal_seed3 $RUNS/reveal_seed4
  stamp $RUNS/reveal_ensemble5
fi
rm -rf $RUNS/reveal_seed0_rerun   # superseded by reveal_seed0_retrain

# --- shortcut probe: training on the public development answers -------------
mkdir -p checkpoints/features_tpd
for sp in dev test; do [ -f checkpoints/features_tpd/cones_word_$sp.pkl ] || cp checkpoints/features/cones_word_$sp.pkl checkpoints/features_tpd/; done
repredict $RUNS/reveal_train_plus_dev reveal_train_plus_dev $RUNS --cache-dir checkpoints/features_tpd

# --- shortcut probes: perfect re-implementation of the generator ------------
python $H/probe_generator.py checkpoints/bench_probe
if ! fresh $RUNS/probe_template_knn; then
  python -m baseline.structural_knn --name probe_template_knn --bench-dir checkpoints/bench_probe --results-dir $RUNS; stamp $RUNS/probe_template_knn
fi
if ! fresh $RUNS/probe_train_at_test_widths; then
  mkdir -p checkpoints/features_probe
  for sp in dev test; do [ -f checkpoints/features_probe/cones_word_$sp.pkl ] || cp checkpoints/features/cones_word_$sp.pkl checkpoints/features_probe/; done
  python -m method.train --name probe_train_at_test_widths --seed 0 --bench-dir checkpoints/bench_probe --cache-dir checkpoints/features_probe --results-dir $RUNS
  stamp $RUNS/probe_train_at_test_widths
fi

# --- score all variants with the same evaluators ----------------------------
python eval/train/evaluate.py --results-root $RUNS --output $H/scores_train_variants.json > $H/evaluate_train_variants.log
python eval/test/evaluate.py --results-root $RUNS --output $H/scores_test_variants.json > $H/evaluate_test_variants.log
for m in results/*/; do
  n=$(basename $m); mkdir -p $H/official/$n
  cp $m/predictions.jsonl $m/run_config.json $H/official/$n/ 2>/dev/null || true
  cp $m/train_log.jsonl $H/official/$n/ 2>/dev/null || true
done
echo "hardening job 2 finished"
