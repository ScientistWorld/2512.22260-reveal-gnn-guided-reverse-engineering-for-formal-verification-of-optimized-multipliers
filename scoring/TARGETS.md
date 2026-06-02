# Evaluation Targets

## Primary: architecture_inference
Tests whether a submitted system can recover the three multiplier stage choices
from optimized gate-level netlists on held-out multiplier designs.
- **Metrics**: `ppg_top1_accuracy`, `ppa_top1_accuracy`, `fsa_top1_accuracy`, and `architecture_exact_accuracy` (higher is better)
- **Additional FSA metrics**: `fsa_top2_accuracy` and `fsa_top3_accuracy` when ranked FSA predictions are available (higher is better)
- **Template metrics**: `template_top1_accuracy` and `template_top3_accuracy` when full template predictions are available (higher is better)
- **How to run**: place prediction JSON or JSONL artifacts in `results/`, then run `python eval/evaluate.py`

## Constraint: verification_success
Tests whether the inferred architecture choices lead to successful formal
verification outcomes rather than only good stage labels.
- **Metrics**: `solved_rate` and `template_equivalence_success_rate` (higher is better)
- **Failure metrics**: `timeout_rate` and `memoryout_rate` when present (lower is better)
- **Resource metrics**: `avg_runtime_s` and `avg_peak_memory_mb` when present (lower is better)
- **Robustness metric**: `non_equivalence_detection_rate` when buggy or inequivalent cases are present (higher is better)
- **How to run**: include per-case solver status, equivalence, runtime, or memory fields in `results/`, then run `python eval/evaluate.py`

## Ablation: ablation_metrics
Tests whether reported variants preserve the main task performance when optional
ablation artifacts are supplied.
- **Metrics**: any numeric ablation metrics provided under `ablation`, `ablations`, or `ablation_*` fields (directions follow the underlying metric name)
- **How to run**: place an ablation metrics JSON artifact in `results/`, then run `python eval/evaluate.py`
