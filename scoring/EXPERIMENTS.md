# Experiment Overview

## architecture_inference_accuracy
Tests the central prediction task: given optimized multiplier netlists, the
system should identify the architectural choices used by each multiplier stage.
The experiment evaluates stage-wise correctness, exact full-architecture
correctness, ranked FSA success, rank quality, and macro accuracy across
held-out multiplier sizes and optimization settings. When comparison methods
are present, they are scored on the same rows and metrics.

## verification_proxy
Tests whether the predicted architecture information is usable for downstream
formal verification. The experiment records whether the candidate list contains
the correct template family for the case, which is the condition needed before
equivalence checking can certify the optimized circuit against a reference. It
also reports the worst success rate across optimization settings. When
comparison methods are present, they are scored on the same rows and metrics.
