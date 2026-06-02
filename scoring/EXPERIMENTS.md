# Experiment Overview

## architecture_inference
Tests the central prediction task: given optimized multiplier netlists, the
system should identify the architectural choices used by each of the multiplier
stages. The experiment evaluates stage-wise correctness, exact full-architecture
correctness when all stage labels are present, and ranked FSA or template
success when the submitted artifacts include ranked candidates.

## verification_success
Tests whether the predicted architecture information is useful for the
downstream formal verification workflow. This experiment measures how often
cases are solved or proven template-equivalent, and records failure modes and
resource usage when those fields are present in the artifacts.

## ablation_metrics
Tests optional ablation artifacts supplied by a submission. These metrics are
intended to show whether variant systems retain or lose performance on the same
architecture-inference and verification questions, without prescribing how any
variant is implemented.
