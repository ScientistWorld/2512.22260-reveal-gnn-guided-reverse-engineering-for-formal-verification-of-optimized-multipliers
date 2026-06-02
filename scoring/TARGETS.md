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

## Diagnostic: ablation_components
Ablation artifacts are evaluated into `scoring/ablation_diagnostics.json` when
present, but they are not part of the official `scores.json` contract. The
scaled synthetic benchmark preserves the ReVEAL computation path, but its
ablation magnitudes are not directly comparable with the paper's Yosys/ABC AIG
Table 8 results.
