# Experiment Overview

Both experiments are scored on the same hidden test: 810 logic-optimized
multiplier netlists at bit-widths 32–128. Every one of these widths is larger
than the widest training circuit except 32 bits, which is only slightly larger.
The visible development slice has the same structure at widths 36–96.

## architecture_inference_accuracy
Establishes whether a system can recover the design of an optimized multiplier
from its gate-level netlist alone, and whether this survives extrapolation to
larger circuits. It reports three numbers:
- exact recovery of the full three-stage architecture;
- the quality of the ranked final-adder candidates;
- exact recovery at the largest bit-width.

The last of these is the scalability constraint: a system must not trade the
large circuits for the small ones.

## verification_proxy
Establishes whether the predictions are usable for formal verification, where
a small number of candidate templates are checked against the circuit. A case
succeeds when the correct template is among the submitted candidates. The
experiment also reports the worst success rate over (bit-width, optimization
operator) groups. This is the uniformity constraint: no width or optimization
operator may be left behind.
