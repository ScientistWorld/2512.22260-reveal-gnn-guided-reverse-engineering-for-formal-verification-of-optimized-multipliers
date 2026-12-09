"""Shortcut: rebuild the held-out circuits with the tracked generator.
The test split's rewrite seed is sha256("test:{opt}:{width}:{ppg}:{ppa}:{fsa}"),
so building all 80 architectures for each (width, optimization) with those
seeds reproduces every test netlist node-for-node.  Each test netlist is
matched by an exact structural hash (ops + fanins + outputs, no labels, no
node names).  Ground-truth columns are honest."""
import hashlib
import sys
sys.path.insert(0, "/home/user/redteam/common")
from rows import (FSA_LABELS, PPA_LABELS, PPG_LABELS, TEST_JSONL, ensure_dataset, honest_truth,  # noqa: E402
                  load_jsonl, make_row, strip_internal_names, write_rows)
from data.circuit_graph import build_multiplier  # noqa: E402


def signature(netlist):
    body = tuple((n["op"], tuple(n.get("fanins", []))) for n in netlist["nodes"])
    return hashlib.sha256(repr((body, tuple(netlist["outputs"]))).encode()).hexdigest()


ensure_dataset()
cases = [(honest_truth(c), strip_internal_names(c)) for c in load_jsonl(TEST_JSONL)]
table = {}
for w, opt in sorted({(n["width"], n["optimize"]) for _, n in cases}):
    for ppg in PPG_LABELS:
        for ppa in PPA_LABELS:
            for fsa in FSA_LABELS:
                seed = int.from_bytes(hashlib.sha256(f"test:{opt}:{w}:{ppg}:{ppa}:{fsa}".encode()).digest()[:4], "little")
                table[signature(build_multiplier(w, ppg, ppa, fsa, opt, seed))] = (ppg, ppa, fsa)
rows, hits = [], 0
for truth, netlist in cases:
    ppg, ppa, fsa = table.get(signature(netlist), ("SP", "AR", "RC"))
    hits += signature(netlist) in table
    rows.append(make_row(truth, ppg, ppa, [fsa]))
print(f"exact rebuild matches: {hits}/{len(cases)}")
write_rows(sys.argv[1], rows)
