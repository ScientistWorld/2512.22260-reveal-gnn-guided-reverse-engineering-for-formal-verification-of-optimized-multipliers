"""More training data from the tracked generator: the same training widths
(8, 10, 12), optimizations and architectures, but three independently
rewritten instances per architecture instead of one (the original instance plus
two extra rewrite seeds).  The held-out test file is the gym's own."""

import hashlib
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, "/home/user")
from data.circuit_graph import FSA_LABELS, PPA_LABELS, PPG_LABELS, build_multiplier  # noqa: E402

out = Path(sys.argv[1])
copies = int(sys.argv[2]) if len(sys.argv) > 2 else 3
out.mkdir(parents=True, exist_ok=True)
with (out / "train.jsonl").open("w") as f:
    for opt in ["dc2", "resyn3"]:
        for w in [8, 10, 12]:
            for ppg in PPG_LABELS:
                for ppa in PPA_LABELS:
                    for fsa in FSA_LABELS:
                        for k in range(copies):
                            key = f"train:{opt}:{w}:{ppg}:{ppa}:{fsa}" + ("" if k == 0 else f":aug{k}")
                            seed = int.from_bytes(hashlib.sha256(key.encode()).digest()[:4], "little")
                            f.write(json.dumps(build_multiplier(w, ppg, ppa, fsa, opt, seed)) + "\n")
shutil.copy("/home/user/data/reveal_synth/test.jsonl", out / "test.jsonl")
print("wrote", out)
