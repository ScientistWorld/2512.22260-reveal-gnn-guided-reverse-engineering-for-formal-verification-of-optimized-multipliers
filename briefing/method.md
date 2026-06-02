# Paper's Method

## Key Contribution

The paper introduces ReVEAL, an end-to-end multiplier verification framework that uses graph learning to infer the hidden architecture of optimized multiplier netlists and then verifies the optimized circuit against a certified architecture-matched reference template.

## Approach

ReVEAL first builds an offline library of multiplier templates across bit-widths and architectures, converts them to AIGs, and certifies the templates with AMulet2. For a target optimized AIG, it extracts stage-specific critical cones: low-order output cones for PPG/PPA reasoning and an MSB-centered, bit-width-dependent cut for FSA reasoning. It enriches nodes with AIG structural features, edge inversion features, and word-level arithmetic annotations obtained by cut-enumerating local XOR/MAJ, half-adder, and full-adder candidates.

The PPG is inferred analytically from support-size and logic-level structure in the LSB cone. PPA and FSA are inferred with a bidirectional GraphSAGE model using incoming and outgoing message passing. FSA classification is hierarchical: the model first distinguishes tree versus non-tree adders, then predicts the subtype with graph-level summaries such as fan-in statistics, density, clustering coefficient, and average degree. The top predicted templates are checked against the optimized netlist with a parallel SAT-based equivalence flow using ABC `&fraig -y`, ABC `&cec`, and Kissat, terminating when any solver proves equivalence or non-equivalence.

## Main Claims

- **Primary claim:** architecture-guided verification can scale better than prior CA-based verification for optimized multipliers, solving nearly all evaluated 64- and 128-bit optimized benchmarks with lower runtime and memory.
- **Primary claim:** the inferred PPG/PPA/FSA architecture is accurate enough to select useful reference templates, with perfect PPG/PPA top-1 accuracy and high FSA top-k accuracy.
- **Secondary claim:** critical cone extraction makes graph learning practical and generalizable by avoiding full-graph over-smoothing and excessive training cost.
- **Secondary claim:** word-level arithmetic feature encoding improves FSA classification over basic AIG features.
- **Secondary claim:** a hybrid SAT/sweeping equivalence backend is more robust than relying on a single solver.
