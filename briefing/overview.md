# Overview

- **Paper ID:** 2512.22260
- **Title:** ReVEAL: GNN-Guided Reverse Engineering for Formal Verification of Optimized Multipliers
- **Domain:** Formal verification / EDA / graph learning for arithmetic circuits
- **TL;DR:** The paper uses architecture inference on optimized multiplier netlists to select certified reference designs and make formal equivalence checking faster and more scalable.

## Short Summary

The paper addresses formal verification of logic-optimized integer multipliers, where synthesis obscures the original word-level arithmetic structure and causes computer-algebra-based verification to time out or consume excessive memory. It frames the task as identifying the multiplier's partial-product generator, partial-product accumulator, and final-stage adder architecture from an optimized AIG netlist, then checking equivalence to a certified matching template. The reported system generalizes from 32-60 bit training designs to unseen 64-, 128-, and 256-bit multipliers. On the main 64/128-bit benchmark set, it solves 255 of 256 cases and reports substantially lower runtime and memory than recent CA-based tools.

## Key Results

- Architecture inference reaches 100% top-1 accuracy for PPG, 100% top-1 accuracy for PPA, and 85%/97%/98% top-1/top-2/top-3 accuracy for FSA.
- In Table 5, ReVEAL solves 64/64 64-bit dc2, 64/64 64-bit resyn3, 64/64 128-bit dc2, and 63/64 128-bit resyn3 cases, while DynPOO solves 52/64, 55/64, 39/64, and 45/64 respectively.
- The paper reports average verification runtime and memory of 174.34 s and 75.01 MB versus 936.40 s and 1,374.40 MB for Dyn-PhaseOrderOpt, plus a 13.39x runtime speedup over RefSCAT on extensively optimized multipliers.
