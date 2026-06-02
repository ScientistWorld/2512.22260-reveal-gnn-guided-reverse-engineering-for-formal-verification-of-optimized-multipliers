# Evaluation Targets

## Primary: architecture_inference_accuracy
Tests whether a system can recover multiplier stage choices from optimized
gate-level netlists on held-out designs.
- **Metrics**: `ppg_top1_accuracy`, `ppa_top1_accuracy`, `fsa_top1_accuracy`, `fsa_top2_accuracy`, `fsa_top3_accuracy`, and `architecture_top1_accuracy` (higher is better)
- **How to run**: place prediction JSONL artifacts under `results/<run_name>/predictions.jsonl`, then run `bash scripts/evaluate.sh`

## Constraint: verification_proxy
Tests whether the ranked architecture predictions include a candidate template
that can be sent to equivalence checking.
- **Metric**: `template_verification_success` (higher is better)
- **How to run**: include `template_verified` for each prediction row, then run `bash scripts/evaluate.sh`

## Diagnostic: ablation_diagnostics
The evaluator writes ablation metrics to `scoring/ablation_diagnostics.json`
when ablation prediction artifacts are present. These diagnostics are useful
for interpreting whether cone extraction and word-level features help on the
scaled synthetic benchmark, but they are not official paper-consistency targets
because the substitute generator produces easier ablation cases than the
paper's original optimized AIG benchmark.
