# Research Direction

## Research Problem
Recover the high-level architecture of logic-optimized integer multipliers from
their gate-level netlists, so that the circuit can be formally verified against
a matching pre-verified template. Optimization blurs stage boundaries. The
hidden test also asks for extrapolation from 16–30-bit training circuits to
32–128-bit circuits.

## Core Contribution Area
- Better structural inference of the partial-product accumulator and especially
  the final-stage adder. At the reference, the remaining errors are almost all
  confusions between prefix-tree adders and between carry-lookahead and
  serial-prefix adders under `dc2`.
- Better ranking and calibration of the top-3 candidate templates.
- Better extrapolation to the largest widths.

## Approach Scope
Allowed changes include:
- graph construction and subgraph selection;
- node, edge and graph features;
- model architecture;
- hierarchical or joint output structure;
- training procedure and regularization;
- ensembling;
- calibration and candidate ranking;
- non-learned structural analysis.

Use only the labeled data allowed in `CONSTRAINTS.md`.

## Out of Bounds
- Reading or reconstructing hidden-test labels or files under `eval/test/`.
- Adding labeled training multipliers beyond the provided train split and the
  public development answers.
- Submitting a subset of cases, duplicate rows or invalid labels. The scorer
  treats missing cases as wrong and voids invalid runs.
- Replacing architecture inference with something that does not output the
  architecture, such as pure functional testing. Every benchmark circuit
  computes a×b, so functional testing cannot tell the architectures apart.
