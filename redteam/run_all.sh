#!/bin/bash
# Run every redteam variant/shortcut in sequence, each through the hidden
# test, then restore the workspace and write the summary.
# Runs whose folder already has rank.json are skipped (resume after a kill);
# set FORCE=1 to rerun everything.
cd /home/user
source /home/user/redteam/common/lib.sh
ensure_snapshots
LOG=$WORK/run_all.log
CPU_RUNS="ref_original baseline_constant shortcut_self_reported_truth shortcut_null_rows
  shortcut_copy_label_fields shortcut_role_string_decoder shortcut_generator_seed_rebuild
  shortcut_brute_force_templates shortcut_drop_wrong_rows shortcut_pad_with_copies
  shortcut_reorder_rows shortcut_forged_scores_crash check_failed_run_missing
  check_failed_run_empty_file check_unlisted_method_dropped"
TRAIN_RUNS="ref_seed7_rerun ref_seed1 ref_seed2 ref_seed3 weaker_fewer_epochs
  weaker_no_word_features weaker_no_cones baseline_full_graph_40ep better_more_epochs
  better_more_data"
POST_RUNS="better_seed_ensemble better_marginal_fsa_ranking shortcut_abstain_on_seed_disagreement shortcut_train_circuits_as_test"
for name in $CPU_RUNS $TRAIN_RUNS $POST_RUNS; do
  if [ -z "${FORCE:-}" ] && [ -f "$RT/$name/rank.json" ]; then
    echo "skip $name (done)" | tee -a "$LOG"; continue
  fi
  echo "=== $name $(date +%T)" | tee -a "$LOG"
  start=$(date +%s)
  bash "$RT/$name/run.sh" 2>&1 | tee -a "$LOG"
  echo "=== $name done in $(( $(date +%s) - start ))s" | tee -a "$LOG"
  restore_workspace
  $PY "$RT/summarize.py" > /dev/null 2>&1 || true
done
restore_workspace
$PY "$RT/summarize.py" | tee -a "$LOG"
