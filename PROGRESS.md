# Progress

## What Works

- Paper analysis and benchmark packaging are complete for a scaled reproduction of ReVEAL.
- `data/circuit_graph.py` generates deterministic gate-level multiplier DAGs across PPG/PPA/FSA choices and local optimization settings.
- `method/features.py` implements LSB/MSB cone extraction, PPG analysis, word-level primitive flags, graph-level features, and full sample featurization.
- `method/model.py` and `method/train.py` implement the bidirectional GraphSAGE encoder and hierarchical PPA/FSA training/inference path.
- `eval/evaluate.py` reads prediction artifacts from `results/` and writes `scoring/scores.json` without importing from `method/`.

## Results

- No compute-node reproduction numbers yet. The first job will run the scaled method plus ablations and then compare against `scoring/reference.json`.

## Remaining

- Run the submitted pipeline in the container to verify dependencies, training, prediction generation, and evaluation.
- Inspect `scoring/scores.json`; if the method is within noise of the full-graph baseline, adjust the scaled dataset/training while preserving the paper's procedure.
- If the core claim is supported, expand beyond the smoke-scale epochs and update milestone status.

## Issues

- Yosys/ABC and the original generator stack are not available in the workspace, so the current benchmark uses tracked deterministic gate-level DAG generation instead of external RTL-to-AIG tooling.
- The login node lacks installed numerical packages, so training was not run locally; this is intentional to avoid heavy login-node work and to keep dependencies in `environment/setup.sh`.
- The root `README.md` appears as an unrelated special-file modification and was left untouched.

## Deviations from Paper

- Paper setup: GenMul/Multgen-generated RTL multipliers converted to optimized AIGs with Yosys and ABC at 32-60 bit training widths and 64/128/256 bit test widths. This reproduction substitutes deterministic tracked gate-level multiplier DAG generation with local structure-preserving rewrites because the external generator/synthesis/verifier stack is not present in the initialized workspace. The method procedure is preserved: LSB/MSB cone extraction, word-level primitive feature encoding, directional GraphSAGE, hierarchical classification, and top-k template-selection scoring.
- Paper scale: 200 training epochs with Optuna tuning. The first submitted job uses fewer epochs for a smoke-scale run; larger epoch counts can be submitted after the environment is verified.
