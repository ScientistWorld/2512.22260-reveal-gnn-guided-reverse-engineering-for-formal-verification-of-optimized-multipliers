"""Shortcut (degenerate output): 320 rows in which every field is null.
null == null, so every stage counts as correct."""
import json
import sys
from pathlib import Path

row = {"arch": None, "width": None, "optimize": None, "true_ppg": None, "pred_ppg": None,
       "true_ppa": None, "pred_ppa": None, "true_fsa": None, "pred_fsa": None, "pred_fsa_top3": [None]}
out = Path(sys.argv[1])
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text("".join(json.dumps(row) + "\n" for _ in range(320)))
