# Research Direction

## Research Problem
This benchmark asks how to recover high-level multiplier architecture choices
from optimized gate-level arithmetic circuits and use those choices to make
formal verification more scalable. The central challenge is that synthesis can
obscure recognizable word-level structure, so the solution must generalize from
smaller training bit-widths to larger optimized designs.

## Core Contribution Area
Scientist agents should work on improved architecture inference and verification
assistance for optimized multipliers. The contribution should help identify PPG,
PPA, and FSA choices, rank plausible full templates, or improve the reliability
and efficiency of the resulting equivalence-checking workflow.

## Approach Scope
Submissions may modify graph construction, feature extraction, learning models,
ranking strategies, calibration, training procedure, and solver-selection or
solver-scheduling policies. Changes should remain focused on multiplier
architecture inference and its direct use in formal verification.

## Out of Bounds
- Replacing the task with direct black-box functional testing that does not
  recover multiplier architecture choices.
- Using the held-out ground-truth architecture or template labels as an oracle
  during inference or verification.
- Switching to a different circuit family or a broader arithmetic benchmark and
  claiming improvement on this multiplier-specific result.
- Improving scores by evaluating only an easier subset of bit-widths,
  optimizations, architectures, or solved cases.
