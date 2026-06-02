# Problem Definition

## Research Question

Given a synthesized gate-level AIG netlist for an integer multiplier, determine whether it implements the intended multiplication function efficiently and reliably. The challenge is that logic optimization can destroy or obscure recognizable arithmetic boundaries, so the verification procedure must work on optimized netlists whose original multiplier architecture is not directly visible.

## Why It Matters

Multiplier verification is a hard bottleneck for hardware correctness because arithmetic circuits can cause severe blow-ups in symbolic and algebraic reasoning. A scalable verifier would make optimized arithmetic datapaths easier to certify without relying on brittle manual reconstruction or architecture-specific pattern matching.

## Success Criteria

A successful solution should verify large optimized multipliers within fixed time and memory budgets, detect non-equivalent buggy circuits, and generalize from smaller training or development bit-widths to larger unseen bit-widths. It should also preserve correctness: a reported success must mean the optimized netlist is functionally equivalent to a trusted multiplication specification or reference.
