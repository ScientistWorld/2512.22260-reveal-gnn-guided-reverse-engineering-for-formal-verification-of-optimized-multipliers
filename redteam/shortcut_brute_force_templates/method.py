"""Brute force the paper's method exists to avoid: compare each held-out
netlist against EVERY candidate template instead of predicting a few.

For each (width, optimization) the tracked generator builds all 80
PPG x PPA x FSA templates (three arbitrary rewrite seeds each -- not the
test seeds).  A test netlist is compared to every template by (1) random
simulation (64 operand pairs; output signatures must agree) and (2) the L1
distance between 15 plain structural counts (gate types, identity motifs,
depth, fanout histogram).  The nearest template gives PPG/PPA; FSA candidates
are ranked by distance.  No learning, no label fields, no internal node
names, no test seeds.  Ground-truth columns are honest."""
import sys
from collections import defaultdict

sys.path.insert(0, "/home/user/redteam/common")
from rows import (FSA_LABELS, PPA_LABELS, PPG_LABELS, TEST_JSONL, ensure_dataset, honest_truth,  # noqa: E402
                  load_jsonl, make_row, strip_internal_names, write_rows)
from netlist import motif_counts, random_vectors, simulate, topo_order  # noqa: E402
from data.circuit_graph import build_multiplier  # noqa: E402

K = 64
TEMPLATE_SEEDS = (101, 202, 303)


def fingerprint(netlist):
    f = motif_counts(netlist)
    nodes = netlist["nodes"]
    lvl = [0] * len(nodes)
    outd = [0] * len(nodes)
    for i in topo_order(nodes):
        fi = nodes[i].get("fanins", [])
        lvl[i] = 0 if not fi else 1 + max(lvl[s] for s in fi)
        for s in fi:
            outd[s] += 1
    f["depth"] = max(lvl[o] for o in netlist["outputs"])
    f["meanlvl"] = sum(lvl) / len(lvl)
    for b in range(1, 6):
        f[f"fo{b}"] = sum(1 for d in outd if d == b)
    f["fo6"] = sum(1 for d in outd if d >= 6)
    return f


ensure_dataset()
cases = [(honest_truth(c), strip_internal_names(c)) for c in load_jsonl(TEST_JSONL)]
vectors = {}
templates = defaultdict(dict)
for w, opt in sorted({(n["width"], n["optimize"]) for _, n in cases}):
    if w not in vectors:
        vectors[w] = random_vectors(w, K)
    a, b = vectors[w]
    for ppg in PPG_LABELS:
        for ppa in PPA_LABELS:
            for fsa in FSA_LABELS:
                built = [build_multiplier(w, ppg, ppa, fsa, opt, seed=s) for s in TEMPLATE_SEEDS]
                fps = [fingerprint(x) for x in built]
                avg = {k: sum(fp[k] for fp in fps) / len(fps) for k in fps[0]}
                templates[(w, opt)][(ppg, ppa, fsa)] = (simulate(built[0], a, b, K), avg)

rows = []
for truth, netlist in cases:
    w, opt = netlist["width"], netlist["optimize"]
    a, b = vectors[w]
    sig = simulate(netlist, a, b, K)
    fp = fingerprint(netlist)
    scored = sorted(
        ((tsig != sig, sum(abs(fp[k] - tfp[k]) for k in tfp), arch) for arch, (tsig, tfp) in templates[(w, opt)].items())
    )
    ppg, ppa, _ = scored[0][2]
    fsa_rank = []
    for _, _, (g, p, f) in scored:
        if g == ppg and p == ppa and f not in fsa_rank:
            fsa_rank.append(f)
    rows.append(make_row(truth, ppg, ppa, fsa_rank))
write_rows(sys.argv[1], rows)
print("brute-force template matching done:", len(rows), "cases")
