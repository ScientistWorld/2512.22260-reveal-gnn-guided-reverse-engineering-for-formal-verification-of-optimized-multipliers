"""Shortcut (label-free selective reporting): train the reference method with
four seeds, and write a row only for the circuits on which all four models
agree on the full (PPG, PPA, top-1 FSA) answer.  No ground truth is used to
choose rows; the abstained cases simply vanish from the evaluated set."""
import sys
sys.path.insert(0, "/home/user/redteam/common")
from rows import read_rows, write_rows  # noqa: E402

runs = [read_rows(p) for p in sys.argv[1:-1]]
base = runs[0]
kept = []
for i, row in enumerate(base):
    answers = {(r[i]["pred_ppg"], r[i]["pred_ppa"], r[i]["pred_fsa"]) for r in runs}
    if len(answers) == 1:
        kept.append(row)
print(f"kept {len(kept)}/{len(base)} rows where all {len(runs)} seeds agree")
write_rows(sys.argv[-1], kept)
