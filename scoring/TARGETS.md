# Evaluation Targets

## Primary: architecture_inference_accuracy
Tests whether a system can recover multiplier stage choices from optimized
gate-level netlists on held-out designs.
- **Metrics**: `ppg_top1_accuracy`, `ppa_top1_accuracy`, `fsa_top1_accuracy`, `fsa_top2_accuracy`, `fsa_top3_accuracy`, `fsa_mean_reciprocal_rank`, `architecture_top1_accuracy`, and `architecture_group_macro_accuracy` (higher is better)
- **How to run**: place prediction JSONL artifacts under `results/<run_name>/predictions.jsonl`, then run `bash scripts/evaluate.sh`

## Constraint: verification_proxy
Tests whether the ranked architecture predictions include a candidate template
that can be sent to equivalence checking.
- **Metrics**: `template_verification_success` and `worst_optimize_template_success` (higher is better)
- **How to run**: include true and predicted PPG/PPA/FSA fields for each prediction row, then run `bash scripts/evaluate.sh`

## Diagnostic: ablation_components
Reduced-system artifacts are included as scored comparison methods when present
and are also summarized in `scoring/ablation_diagnostics.json`. Their magnitudes
are diagnostics for this scaled synthetic gym and are not intended to reproduce
the paper's Yosys/ABC AIG Table 8 ablation values exactly.
