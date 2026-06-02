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

## Ablation: ablation_components
Tests whether removing the required cone extraction or word-level feature
signals degrades the same inference and template-selection metrics.
- **Metrics**: `ppa_top1_accuracy`, `fsa_top1_accuracy`, `fsa_top3_accuracy`, and `template_verification_success` (higher is better)
- **How to run**: run `bash scripts/baseline.sh reveal_no_cone`, `bash scripts/baseline.sh reveal_no_word_features`, or `bash scripts/baseline.sh baseline_full_graph`, then evaluate.
