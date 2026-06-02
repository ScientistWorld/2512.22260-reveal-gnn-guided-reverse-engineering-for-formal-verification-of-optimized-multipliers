# Evaluation

## Metrics

- **Architecture identification accuracy:** top-k classification accuracy for the three multiplier stages: PPG, PPA, and FSA. Higher is better.
- **Verification success rate:** number of benchmark circuits conclusively verified within the timeout and memory limit. Higher is better.
- **Timeouts and memory-outs:** counts of cases exceeding the 3600 s timeout or 8 GB memory limit. Lower is better.
- **Runtime:** wall-clock seconds for preprocessing, inference, equivalence checking, and total verification. Lower is better.
- **Peak memory:** memory consumed during verification. Lower is better.
- **Bug detection:** ability to report non-equivalence on deliberately corrupted multiplier netlists. Higher detection rate and lower detection time are better.
- **Ablation accuracy:** change in stage-identification top-k accuracy when key components are removed or replaced. Larger drops indicate the component is useful.

## Baselines and Targets

Primary verification baselines are AMulet-2.2, RevSCA-2.0, DynPOO/Dyn-PhaseOrderOpt, and RefSCAT. The paper's main target is to match or exceed ReVEAL's reported verification coverage while reducing runtime and memory: 255/256 solved cases across 64- and 128-bit dc2/resyn3 benchmarks, 174.34 s average runtime, and 75.01 MB average memory. For architecture identification, the target is 100% PPG top-1, 100% PPA top-1, and 85%/97%/98% FSA top-1/top-2/top-3 accuracy. For ablations, the reference drops are especially large without cone extraction and smaller but measurable without word-level features.

## Evaluation Protocol

Use multiplier designs generated from the paper's supported architecture families and convert all circuits to AIG format consistently. Train or tune only on even-numbered bit-widths from 32 to 60 bits, then evaluate on unseen 64-, 128-, and 256-bit designs. Apply the same synthesis optimizations used in the paper, especially ABC `dc2` and `resyn3`, and report results separately by optimization and bit-width. Use a 3600 s timeout and 8 GB memory limit per case. For verification comparisons, count solved, timeout, memory-out, and incorrect "buggy" reports, and summarize runtime and memory over the same benchmark set. For buggy-circuit tests, evaluate on corrupted versions of optimized 64-bit AIGs and require a conclusive non-equivalence result.
