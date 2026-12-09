"""Build the multiplier architecture-inference benchmark (gym maintainers only).

Writes
  data/benchmark/train.jsonl.xz   labeled training netlists   (widths 16..30)
  data/benchmark/dev.jsonl.xz     unlabeled development cases (widths 36, 44, 56, 96)
  data/benchmark/test.jsonl.xz    unlabeled hidden-test cases (widths 32, 40, 48, 64, 128)
  eval/train/dev_answers.json     answers for the development cases
  eval/test/test_answers.json     answers for the hidden-test cases

Pipeline per case: eval/test/multgen.py builds the multiplier AIG with a
random implementation style, ABC optimizes it with `dc2` or `resyn3` (the
operators used by the paper), and both the unoptimized and optimized netlists
are checked against a*b by random simulation.  Netlists are re-encoded as
canonical binary AIGER without names or comments.

The test style seeds and case ids derive from eval/test/secret.json, so the
hidden test cannot be regenerated without eval/test/.

Usage: python eval/test/build_benchmark.py [--abc data/downloads/bin/abc]
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import lzma
import os
import random
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))

import multgen as M  # noqa: E402
from data.aig import decode_aiger, encode_aiger  # noqa: E402

TRAIN_WIDTHS = list(range(16, 31, 2))
DEV_WIDTHS = [36, 44, 56, 96]           # one optimization operator per architecture
TEST_WIDTHS = [32, 40, 48, 64]          # every architecture under both operators
TEST_SPARSE_WIDTHS = [128]              # one operator per architecture (keeps the file < 50 MB)
OPTS = ["dc2", "resyn3"]
ABC_SCRIPTS = {
    "dc2": "dc2",
    # abc.rc alias resyn3 = "b; rs; rs -K 6; b; rsz; rsz -K 6; b; rsz -K 5; b"
    "resyn3": "balance; resub; resub -K 6; balance; resub -z; resub -z -K 6; balance; resub -z -K 5; balance",
}
ARCHS = [(p, a, f) for p in M.PPG_LABELS for a in M.PPA_LABELS for f in M.FSA_LABELS]


def _h(text: str) -> int:
    return int.from_bytes(hashlib.sha256(text.encode()).digest()[:8], "little")


def _specs(secret: str):
    train = []
    for w in TRAIN_WIDTHS:
        for opt in OPTS:
            for ppg, ppa, fsa in ARCHS:
                seed = _h(f"train|{w}|{opt}|{ppg}|{ppa}|{fsa}")
                train.append(dict(width=w, optimize=opt, ppg=ppg, ppa=ppa, fsa=fsa, seed=seed))
    for i, spec in enumerate(train):
        spec["case_id"] = f"tr{i:05d}"
    dev = []
    for wi, w in enumerate(DEV_WIDTHS):
        for ai, (ppg, ppa, fsa) in enumerate(ARCHS):
            opt = OPTS[(ai + wi) % 2]
            seed = _h(f"dev|{w}|{opt}|{ppg}|{ppa}|{fsa}")
            dev.append(dict(width=w, optimize=opt, ppg=ppg, ppa=ppa, fsa=fsa, seed=seed))
    test = []
    for w in TEST_WIDTHS:
        for opt in OPTS:
            for ppg, ppa, fsa in ARCHS:
                seed = _h(f"test|{secret}|{w}|{opt}|{ppg}|{ppa}|{fsa}")
                test.append(dict(width=w, optimize=opt, ppg=ppg, ppa=ppa, fsa=fsa, seed=seed))
    for wi, w in enumerate(TEST_SPARSE_WIDTHS):
        for ai, (ppg, ppa, fsa) in enumerate(ARCHS):
            opt = OPTS[(ai + wi + 1) % 2]
            seed = _h(f"test|{secret}|{w}|{opt}|{ppg}|{ppa}|{fsa}")
            test.append(dict(width=w, optimize=opt, ppg=ppg, ppa=ppa, fsa=fsa, seed=seed))
    for split, specs in (("dev", dev), ("test", test)):
        rng = random.Random(_h(f"order|{split}|{secret}"))
        rng.shuffle(specs)
        prefix = "dv" if split == "dev" else "ts"
        for spec in specs:
            spec["case_id"] = prefix + hashlib.sha256(f"id|{split}|{secret}|{spec['seed']}".encode()).hexdigest()[:14]
    return {"train": train, "dev": dev, "test": test}


def _optimize(abc: str, n_pi: int, ands, outputs, opt: str, workdir: str):
    src = os.path.join(workdir, "in.aig")
    dst = os.path.join(workdir, "out.aig")
    with open(src, "wb") as f:
        f.write(encode_aiger(n_pi, ands, outputs))
    if os.path.exists(dst):
        os.remove(dst)
    script = f"read_aiger {src}; strash; {ABC_SCRIPTS[opt]}; write_aiger {dst}"
    proc = subprocess.run([os.path.abspath(abc), "-q", script], capture_output=True, text=True, cwd=workdir)
    if proc.returncode != 0 or not os.path.exists(dst):
        raise RuntimeError(f"ABC failed ({opt}): {proc.stdout[-500:]} {proc.stderr[-500:]}")
    with open(dst, "rb") as f:
        return decode_aiger(f.read())


def build_case(spec, abc: str, workdir: str):
    w = spec["width"]
    g = M.build(w, spec["ppg"], spec["ppa"], spec["fsa"], spec["seed"])
    if not M.check_multiplier(w, g.n_pi, g.ands, g.outputs, lanes=64, seed=spec["seed"] & 0xFFFF):
        raise RuntimeError(f"generator produced a wrong multiplier: {spec}")
    net = _optimize(abc, g.n_pi, g.ands, g.outputs, spec["optimize"], workdir)
    if net["n_pi"] != 2 * w or len(net["outputs"]) != 2 * w:
        raise RuntimeError(f"ABC changed the interface: {spec}")
    if not M.check_multiplier(w, net["n_pi"], net["ands"], net["outputs"], lanes=64, seed=(spec["seed"] >> 16) & 0xFFFF):
        raise RuntimeError(f"optimized netlist is not a multiplier: {spec}")
    blob = encode_aiger(net["n_pi"], net["ands"], net["outputs"])
    return blob, len(g.ands), len(net["ands"])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--abc", default=str(ROOT / "data" / "downloads" / "bin" / "abc"))
    ap.add_argument("--out", default=str(ROOT / "data" / "benchmark"))
    ap.add_argument("--splits", default="train,dev,test")
    ap.add_argument("--limit", type=int, default=0, help="debug: build only the first N cases per split")
    args = ap.parse_args()
    secret = json.loads((HERE / "secret.json").read_text())["salt"]
    specs = _specs(secret)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as workdir:
        for split in args.splits.split(","):
            items = specs[split][: args.limit] if args.limit else specs[split]
            t0 = time.time()
            stats = []
            lines = []
            answers = {}
            for k, spec in enumerate(items):
                blob, before, after = build_case(spec, args.abc, workdir)
                stats.append((before, after))
                rec = {"case_id": spec["case_id"], "width": spec["width"], "optimize": spec["optimize"]}
                if split == "train":
                    rec.update(ppg=spec["ppg"], ppa=spec["ppa"], fsa=spec["fsa"])
                else:
                    answers[spec["case_id"]] = {
                        k2: spec[k2] for k2 in ("ppg", "ppa", "fsa", "width", "optimize")
                    }
                rec["aig"] = base64.b64encode(blob).decode()
                lines.append(json.dumps(rec, separators=(",", ":")))
                if (k + 1) % 100 == 0:
                    print(f"[{split}] {k + 1}/{len(items)} cases, {time.time() - t0:.0f}s", flush=True)
            path = out / f"{split}.jsonl.xz"
            with lzma.open(path, "wt", preset=9) as f:
                f.write("\n".join(lines) + "\n")
            if split == "dev":
                (ROOT / "eval" / "train" / "dev_answers.json").write_text(json.dumps(answers, indent=1, sort_keys=True))
            if split == "test":
                (HERE / "test_answers.json").write_text(json.dumps(answers, indent=1, sort_keys=True))
            avg_b = sum(s[0] for s in stats) / max(1, len(stats))
            avg_a = sum(s[1] for s in stats) / max(1, len(stats))
            print(json.dumps({"split": split, "cases": len(items), "avg_ands_before": round(avg_b), "avg_ands_after": round(avg_a),
                              "bytes": path.stat().st_size, "seconds": round(time.time() - t0)}), flush=True)


if __name__ == "__main__":
    main()
