# Problem Definition

## Research Question

Given the gate-level netlist (an And-Inverter Graph, AIG) of an integer
multiplier that has been aggressively logic-optimized, which architecture was
it built from? A multiplier is described by three stage choices:

- **PPG**, the partial-product generator: simple AND array (`SP`) or radix-4 Booth encoding (`BP`).
- **PPA**, the partial-product accumulator: array (`AR`), Wallace tree (`WT`), Dadda tree (`DT`),
  4:2 compressor tree (`4to2`) or counter-based Wallace tree (`CWT`).
- **FSA**, the final-stage adder:
  - non-tree adders: ripple carry (`RC`), carry-skip (`CK`), carry-lookahead (`CL`) and serial prefix (`SE`);
  - tree adders: Brent–Kung (`BK`), Sklansky (`SK`), Kogge–Stone (`KS`), Ladner–Fischer (`LF`) and Han–Carlson (`HCA`).

Logic optimization (ABC `dc2` or `resyn3`) rewrites the netlist and blurs the
boundaries between these stages. Every circuit computes the same function
(a×b), so simulation alone cannot tell the architectures apart. The task must
be solved from structure, and it must work at bit-widths larger than any seen
in training.

## Why It Matters

Formal verification of optimized multipliers is a bottleneck. Algebraic
verifiers blow up on optimized netlists. If the architecture is known,
however, the circuit can be checked against a pre-verified template of the
same architecture, and that check is fast. A wrong PPG or PPA makes the check
very slow. A wrong FSA is tolerable if the correct one is among a few ranked
candidates, because those candidates can be checked in parallel.

## Success Criteria

A good solution:

- recovers the exact (PPG, PPA, FSA) triple for as many unseen circuits as possible;
- ranks the correct template within its top three candidates for nearly all circuits;
- keeps doing both at the largest bit-width (128 bits, more than 4× the widest training circuit);
- does so uniformly across bit-widths and both optimization operators.
