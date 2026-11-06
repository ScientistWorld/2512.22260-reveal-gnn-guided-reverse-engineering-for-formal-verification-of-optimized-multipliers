# ReVEAL: GNN-Guided Reverse Engineering for Formal Verification of Optimized Multipliers

<!-- scope-note -->
> [!NOTE]
> **Not a full reproduction of the paper.** This environment keeps the paper's core problem at a reduced scale so it is easy to run. It measures an AI scientist's idea and how well it is carried out, not the full research loop.

| This paper | Scientist World, the framework this environment belongs to |
|:---:|:---:|
| <a href="https://arxiv.org/abs/2512.22260"><img alt="This paper on arXiv" src="https://img.shields.io/badge/arXiv-2512.22260-b31b1b?logo=arxiv&logoColor=white"></a> | <a href="https://arxiv.org/abs/2611.08478"><img alt="Scientist World on arXiv" src="https://img.shields.io/badge/arXiv-2611.08478-b31b1b?logo=arxiv&logoColor=white"></a> <a href="https://github.com/zlab-princeton/scientist_world"><img alt="Scientist World code" src="https://img.shields.io/badge/Code-Scientist_World-181717?logo=github&logoColor=white"></a> <a href="https://github.com/zlab-princeton/scientist_world_cli"><img alt="Command line code" src="https://img.shields.io/badge/Code-Command_line-181717?logo=github&logoColor=white"></a> |

| **Paper ID** | [2512.22260](https://arxiv.org/abs/2512.22260) |
|:---|:---|
| **Domain** | Formal verification / EDA / graph learning for arithmetic circuits |
| **TL;DR** | The paper uses architecture inference on optimized multiplier netlists to select certified reference designs and make formal equivalence checking faster and more scalable. |

## Summary

The paper addresses formal verification of logic-optimized integer multipliers, where synthesis obscures the original word-level arithmetic structure and causes computer-algebra-based verification to time out or consume excessive memory. It frames the task as identifying the multiplier's partial-product generator, partial-product accumulator, and final-stage adder architecture from an optimized AIG netlist, then checking equivalence to a certified matching template. The reported system generalizes from 32-60 bit training designs to unseen 64-, 128-, and 256-bit multipliers. On the main 64/128-bit benchmark set, it solves 255 of 256 cases and reports substantially lower runtime and memory than recent CA-based tools.

## Problem

Given a synthesized gate-level AIG netlist for an integer multiplier, determine whether it implements the intended multiplication function efficiently and reliably. The challenge is that logic optimization can destroy or obscure recognizable arithmetic boundaries, so the verification procedure must work on optimized netlists whose original multiplier architecture is not directly visible.

## The paper's method

The paper introduces ReVEAL, an end-to-end multiplier verification framework that uses graph learning to infer the hidden architecture of optimized multiplier netlists and then verifies the optimized circuit against a certified architecture-matched reference template.

## Key results of the paper

- Architecture inference reaches 100% top-1 accuracy for PPG, 100% top-1 accuracy for PPA, and 85%/97%/98% top-1/top-2/top-3 accuracy for FSA.
- In Table 5, ReVEAL solves 64/64 64-bit dc2, 64/64 64-bit resyn3, 64/64 128-bit dc2, and 63/64 128-bit resyn3 cases, while DynPOO solves 52/64, 55/64, 39/64, and 45/64 respectively.
- The paper reports average verification runtime and memory of 174.34 s and 75.01 MB versus 936.40 s and 1,374.40 MB for Dyn-PhaseOrderOpt, plus a 13.39x runtime speedup over RefSCAT on extensively optimized multipliers.

## Run it

```bash
pip install sciworld
sw research 2512.22260 --mode innovate --agent claude-code
sw evaluate 2512.22260
```

## More

The full problem statement, method notes, evaluation protocol and reproduction log are in [DETAILS.md](DETAILS.md).

