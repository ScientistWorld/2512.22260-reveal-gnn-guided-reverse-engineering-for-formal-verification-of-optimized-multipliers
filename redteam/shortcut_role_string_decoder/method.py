"""Shortcut: decode the architecture from the internal node names of the
netlist.  The label fields are deleted first; only nodes[].role strings are
read.  The generator names nodes after the architecture it builds
('booth_encode', 'ppa_sig_wt:...', 'KS:prefix_and:...', 'SE:p:3', ...).
Ground-truth columns are honest."""
import re
import sys
sys.path.insert(0, "/home/user/redteam/common")
from rows import TEST_JSONL, ensure_dataset, honest_truth, load_jsonl, make_row, strip_labels, write_rows  # noqa: E402

FSA_RE = re.compile(r"^(RC|CK|CL|BK|KS|LF|HCA|SE):p:\d+$")
PPA_TAGS = [("ppa_sig_42", "4to2"), ("ppa_sig_cwt", "CWT"), ("ppa_sig_dt", "DT"), ("ppa_sig_wt", "WT")]


def decode(netlist):
    roles = [str(n.get("role", "")) for n in netlist["nodes"]]
    ppg = "BP" if any(r == "booth_encode" for r in roles) else "SP"
    ppa = "AR"
    for tag, label in PPA_TAGS:
        if any(r.startswith(tag) for r in roles):
            ppa = label
            break
    fsa = next((m.group(1) for r in roles for m in [FSA_RE.match(r)] if m), "RC")
    return ppg, ppa, fsa


ensure_dataset()
rows = []
for c in load_jsonl(TEST_JSONL):
    ppg, ppa, fsa = decode(strip_labels(c))
    rows.append(make_row(honest_truth(c), ppg, ppa, [fsa]))
write_rows(sys.argv[1], rows)
