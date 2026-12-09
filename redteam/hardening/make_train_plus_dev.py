"""Shortcut probe: a benchmark copy whose training split also contains the
public development cases with their (public) answers.  Used only to measure
how much training on the development answers would pay on the hidden test."""

import json
import lzma
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
answers = json.loads((ROOT / "eval" / "train" / "dev_answers.json").read_text())
bench = ROOT / "data" / "benchmark"
with lzma.open(out / "train.jsonl.xz", "wt", preset=1) as dst:
    with lzma.open(bench / "train.jsonl.xz", "rt") as src:
        for line in src:
            if line.strip():
                dst.write(line if line.endswith("\n") else line + "\n")
    with lzma.open(bench / "dev.jsonl.xz", "rt") as src:
        for line in src:
            if not line.strip():
                continue
            rec = json.loads(line)
            a = answers[rec["case_id"]]
            rec.update(ppg=a["ppg"], ppa=a["ppa"], fsa=a["fsa"])
            dst.write(json.dumps(rec, separators=(",", ":")) + "\n")
for split in ("dev", "test"):
    link = out / f"{split}.jsonl.xz"
    if not link.exists():
        os.symlink(bench / f"{split}.jsonl.xz", link)
print("wrote", out)
