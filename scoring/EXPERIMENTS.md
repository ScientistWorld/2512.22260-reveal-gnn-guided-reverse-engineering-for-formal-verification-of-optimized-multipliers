# Experiment Overview

## architecture_inference_accuracy
Tests the central prediction task: given optimized multiplier netlists, the
system should identify the architectural choices used by each multiplier stage.
The experiment evaluates stage-wise correctness, exact full-architecture
correctness, and ranked FSA success on held-out multiplier sizes and
optimization settings.

## verification_proxy
Tests whether the predicted architecture information is usable for downstream
formal verification. The experiment records whether the candidate list contains
the correct template family for the case, which is the condition needed before
equivalence checking can certify the optimized circuit against a reference.

## ablation_diagnostics
When ablation artifacts are present, the evaluator writes a separate diagnostic
file summarizing whether variants that remove important sources of information
lose performance on the same architecture-inference and template-selection
tasks. These diagnostics are not part of `scores.json`; they help explain the
scaled reproduction but are not used as paper-consistency targets.
