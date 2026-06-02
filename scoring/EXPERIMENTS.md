# Experiment Overview

## architecture_inference_accuracy
Tests the central prediction task: given optimized multiplier netlists, the
system should identify the architectural choices used by each multiplier stage.
The experiment evaluates stage-wise correctness, exact full-architecture
correctness, ranked FSA success, rank quality, and macro accuracy across
held-out multiplier sizes and optimization settings.

## verification_proxy
Tests whether the predicted architecture information is usable for downstream
formal verification. The experiment records whether the candidate list contains
the correct template family for the case, which is the condition needed before
equivalence checking can certify the optimized circuit against a reference. It
also reports the worst success rate across optimization settings.

## ablation_components diagnostics
When reduced-system artifacts are present, the evaluator writes their metrics to
`scoring/ablation_diagnostics.json` and includes them as comparison methods in
`scoring/scores.json`. These diagnostics compare complete and reduced systems
on the same held-out cases, but the substitute synthetic circuit generator does
not reproduce the paper's Table 8 ablation magnitudes exactly.
