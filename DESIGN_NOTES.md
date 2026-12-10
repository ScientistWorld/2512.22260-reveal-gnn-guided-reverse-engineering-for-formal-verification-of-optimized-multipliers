> **Historical (pre-hardening).** This file describes the earlier toy benchmark (`data/circuit_graph.py`, `eval/evaluate.py`) and its metrics, which no longer exist. The current benchmark, evaluators and results are described in `HARDENING.md`, `briefing/evaluation.md` and `scoring/TARGETS.md`.

# Train/Test Evaluation Design Notes

## Checks
- Read `scripts/evaluate_train.sh` and `scripts/evaluate_test.sh` side by side. The train script calls `eval/train/evaluate.py` and writes `scoring/scores_train.json`; the test script calls `eval/test/evaluate.py` and writes `scoring/scores_test.json`.
- Checked for hardcoded method defaults in the train/test scripts. Both scripts enumerate prediction artifacts through their evaluators rather than fixing a method name.
- Checked for train/test cross-imports and test-slice path leakage inside `eval/train/` and `eval/test/`; none were present.
- Checked for visible paper-agreement metric names in the train/test scoring path and `scoring/reference.json`; none were present.
- Confirmed `scoring/scores_train.json` and `scoring/scores_test.json` do not exist.
- Ran `bash -n` on both train/test shell scripts.

## Changes
- Added `fsa_mean_reciprocal_rank` to both slice evaluators. This rewards placing the correct final-stage adder earlier in the top-three list, making a method that only optimizes top-three inclusion easier to distinguish from a genuinely better ranker.
- Added `architecture_group_macro_accuracy` to both slice evaluators. This macro-averages exact architecture accuracy across width, optimization, PPG, and PPA groups, reducing the reward for overfitting easy or common groups.
- Added `worst_optimize_template_success` to both slice evaluators. This catches methods that preserve the verification proxy on one optimization pass while failing on another.
- Added a top-level `slice` marker to both score outputs so train/test artifacts are not byte-identical in shape.
- Updated `scoring/reference.json` with required metric descriptions and official entries for the new train/test metrics. Coefficients now put less relative weight on plain top-k inclusion and add weight to rank quality and stratified robustness.

## Runtime Concerns For Runner Iteration
- I did not run the evaluators or generate score files in this design-only iteration. The runner should verify that the new metric keys appear in both `scoring/scores_train.json` and `scoring/scores_test.json`.
- The held-out split is still carved from prediction artifacts using a deterministic per-row hash. If future artifacts omit stable fields such as `width`, `optimize`, or `true_*`, the evaluators will still run but the split/grouping quality will degrade.
- `worst_optimize_template_success` can be noisy if a slice contains very few rows for an optimization pass. The current artifact layout appears to include multiple optimization settings, but the runner should watch for very small per-optimization counts.
