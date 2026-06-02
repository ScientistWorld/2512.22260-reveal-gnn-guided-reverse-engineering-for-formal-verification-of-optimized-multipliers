# Scientist Constraints

## Problem Formulation
Submissions must solve the same optimized multiplier reverse-engineering and
verification-assistance problem. Inputs are optimized gate-level multiplier
netlists normalized to AIG-style graph representations, and outputs are
architecture predictions for PPG, PPA, and FSA stages plus optional ranked
template or solver results.

## Data
The benchmark data must remain limited to multiplier designs generated from the
same GenMul and Multgen architecture families, with the same exclusion for
Multgen Booth-encoding templates at bit-widths 4 and above. Training data must
use even bit-widths from 32 through 60. Evaluation data must use held-out 64-,
128-, and 256-bit designs optimized with the same ABC flows, including `dc2`
and `resyn3` when those splits are present.

No additional labeled multiplier architecture datasets may be introduced for
training or model selection. Public tool documentation and unlabeled circuit
processing utilities are allowed only if they do not add new labeled examples
or change the benchmark split.

## Verification Protocol
Verification metrics must be computed against the same reference-template
problem: a submitted system may rank candidate templates, but it must not use
the held-out ground-truth template label as an oracle during verification.
Timeout, memory limit, and solver-status accounting must be reported per case
when claiming verification success.

## Resource Accounting
A submission must report the same metric families emitted by `eval/evaluate.py`
for every artifact it provides. Improvements should not come from hiding failed
cases, omitting timeout cases, or reporting only the easiest optimization or
bit-width subset.

## Compliance Checklist
- [ ] Training uses only the allowed generated multiplier architecture families and training bit-widths
- [ ] Held-out evaluation cases are not used for training or model selection
- [ ] PPG, PPA, and FSA labels are reported without using ground-truth labels at inference time
- [ ] Ranked FSA or template metrics include all submitted candidates in order
- [ ] Solver success, timeout, memory-out, runtime, and memory fields are reported for all verification cases when those metrics are claimed
- [ ] Failed and unsolved cases are retained in the artifacts passed to the evaluator
