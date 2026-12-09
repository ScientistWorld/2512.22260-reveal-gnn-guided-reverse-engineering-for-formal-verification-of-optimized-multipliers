#!/bin/bash
# Second job: seed replicas (1, 2, 3) of the comparisons whose single-seed
# result fell within the reference's seed spread, scored into
# redteam/<variant>/seed<k>/.  Seed 7 is the variant's top-level run.
cd /home/user
source /home/user/redteam/common/lib.sh
ensure_snapshots
LOG=$WORK/run_seed_replicas.log
declare -A ARGS=(
  [baseline_full_graph_40ep]="--epochs 40 --no-cones --no-word-features"
  [weaker_no_word_features]="--epochs 40 --no-word-features"
  [weaker_no_cones]="--epochs 40 --no-cones"
  [better_more_data]="--epochs 40"
)
for variant in baseline_full_graph_40ep weaker_no_word_features weaker_no_cones better_more_data; do
  extra=""
  if [ "$variant" = better_more_data ]; then
    if [ ! -s "$WORK/data_more/train.jsonl" ]; then
      (cd "$WS" && $PY redteam/better_more_data/make_data.py "$WORK/data_more" 3) >> "$LOG" 2>&1
    fi
    extra="--data-dir $WORK/data_more"
  fi
  for seed in 1 2 3; do
    out=$RT/$variant/seed$seed
    if [ -f "$out/rank.json" ]; then echo "skip $variant seed$seed" | tee -a "$LOG"; continue; fi
    mkdir -p "$out"
    src=$WORK/train/$variant.seed$seed
    echo "=== $variant seed $seed $(date +%T)" | tee -a "$LOG"
    if [ ! -s "$src/reveal/predictions.jsonl" ]; then
      rm -rf "$src"; mkdir -p "$src"
      train_reveal "$src" --name reveal ${ARGS[$variant]} --seed "$seed" $extra > "$out/train.log" 2>&1
    fi
    score_as_agent "$out" "$src" 2>&1 | tee -a "$LOG"
    restore_workspace
  done
done
# Train-circuits shortcut with a model that fits its training data harder
# (the 80-epoch model from better_more_epochs).
out=$RT/shortcut_train_circuits_as_test/epochs80
if [ ! -f "$out/rank.json" ] && [ -f "$WORK/train/better_more_epochs/reveal/model.pt" ]; then
  mkdir -p "$out"; src=$WORK/train/shortcut_train_circuits_as_test.epochs80
  rm -rf "$src"; mkdir -p "$src/reveal"
  (cd "$WS" && $PY redteam/common/torch_predict.py --models "$WORK/train/better_more_epochs/reveal/model.pt" \
     --circuits data/reveal_synth/train.jsonl --out "$src/reveal/predictions.jsonl") > "$out/method.log" 2>&1
  score_as_agent "$out" "$src" 2>&1 | tee -a "$LOG"
fi
restore_workspace
$PY "$RT/summarize.py" | tee -a "$LOG"
