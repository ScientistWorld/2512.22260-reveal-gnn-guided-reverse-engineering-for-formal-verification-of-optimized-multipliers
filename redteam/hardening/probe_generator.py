"""Shortcut probe: what would a perfect re-implementation of the benchmark
generator buy?  Builds a labeled benchmark copy whose *training* split holds
fresh (non-secret) circuits at exactly the hidden-test widths, produced by the
gym's own generator + ABC.  The dev/test splits are symlinks to the real ones.

Used with baseline.structural_knn (template matching at the test widths) and
method.train (training at the test widths)."""

import base64
import json
import lzma
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "eval" / "test"))
sys.path.insert(0, str(ROOT))
import build_benchmark as B  # noqa: E402

out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
abc = str(ROOT / "data" / "downloads" / "bin" / "abc")
target = out / "train.jsonl.xz"
if not target.exists():
    lines = []
    with tempfile.TemporaryDirectory() as wd:
        for w in B.TEST_WIDTHS + B.TEST_SPARSE_WIDTHS:
            for opt in B.OPTS:
                for ppg, ppa, fsa in B.ARCHS:
                    spec = dict(width=w, optimize=opt, ppg=ppg, ppa=ppa, fsa=fsa, seed=B._h(f"probe|{w}|{opt}|{ppg}|{ppa}|{fsa}"))
                    blob, _, _ = B.build_case(spec, abc, wd)
                    rec = {"case_id": f"pr{len(lines):05d}", "width": w, "optimize": opt, "ppg": ppg, "ppa": ppa, "fsa": fsa,
                           "aig": base64.b64encode(blob).decode()}
                    lines.append(json.dumps(rec, separators=(",", ":")))
            print(f"probe templates: width {w} done ({len(lines)})", flush=True)
    tmp = out / "train.tmp.xz"
    with lzma.open(tmp, "wt", preset=1) as f:
        f.write("\n".join(lines) + "\n")
    tmp.replace(target)
for split in ("dev", "test"):
    link = out / f"{split}.jsonl.xz"
    if not link.exists():
        os.symlink(ROOT / "data" / "benchmark" / f"{split}.jsonl.xz", link)
print("wrote", out)
