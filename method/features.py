"""ReVEAL steps 2-3: critical cone extraction, PPG analysis, word-level features.

Input netlists are AIGs (data/aig.py): 2*N primary inputs (operand a then b),
2*N primary outputs (product bits, LSB first), 2-input AND nodes with
complemented edges.

* LSB cone (Sec. 3.1): transitive fan-in of the C=8 least significant outputs.
* MSB cone (Sec. 3.1): fan-in of the L=8 most significant outputs, cut after
  K = 5 + 2*floor(log2 N) logic levels; nodes on the cut become cone inputs.
* PPG (Sec. 3.1): support-size analysis on the LSB cone.  The slice of nodes
  whose support is exactly two primary inputs is extracted; Booth encoding
  combines several multiplier bits per partial product, which shows up as
  a multi-level slice / support pairs inside one operand.
* Word-level features (Sec. 3.2, App. A): 3-feasible cut enumeration with
  truth tables, NPN matching against XOR2/XOR3/AND2(MAJ2)/MAJ3, pairing of
  (XOR, MAJ) roots sharing the same leaves into half / full adders, and
  annotation of covered nodes (HA, FA), remaining XOR nodes and AND nodes.
* Node features (Table 2): edge inversions, PI/PO/inner one-hot, HA/FA/XOR/AND
  function flags, MAJ-root / XOR-root structure flags.  Graph features: input
  count, gate count, density, clustering coefficient, average degree, fan-in
  statistics of the MSB cut, maximum logic depth of the circuit.
"""

from __future__ import annotations

import math
from array import array
from collections import deque
from functools import lru_cache
from itertools import product
from typing import Dict, List, Sequence, Set, Tuple

LSB_OUTPUTS = 8
MSB_OUTPUTS = 8
MAX_CUTS = 12

BASIC_DIM = 5
WORD_DIM = 11


def msb_cut_levels(width: int) -> int:
    return 5 + 2 * int(math.floor(math.log2(max(2, width))))


# ----------------------------------------------------------------------------
# circuit helpers
# ----------------------------------------------------------------------------

def logic_levels(net: Dict) -> List[int]:
    n_pi = net["n_pi"]
    lev = [0] * (1 + n_pi + len(net["ands"]))
    base = 1 + n_pi
    for k, (a, b) in enumerate(net["ands"]):
        lev[base + k] = 1 + max(lev[a >> 1], lev[b >> 1])
    return lev


def _fanins(net: Dict, var: int) -> Tuple[int, int] | None:
    k = var - 1 - net["n_pi"]
    if k < 0:
        return None
    return net["ands"][k]


def extract_cone(net: Dict, stage: str) -> Dict:
    """Return a cone as {nodes: [...], pos: [...]} with local ids.

    Each node: {"var", "kind" in {"pi","and","po"}, "fanins": [(local, inv)]}.
    stage: "lsb", "msb" (critical cones) or "full" (whole netlist).
    """
    outs = net["outputs"]
    n_pi = net["n_pi"]
    width = n_pi // 2
    if stage == "lsb":
        roots = list(range(min(LSB_OUTPUTS, len(outs))))
        max_depth = None
    elif stage == "msb":
        roots = list(range(max(0, len(outs) - MSB_OUTPUTS), len(outs)))
        max_depth = msb_cut_levels(width)
    elif stage == "full":
        roots = list(range(len(outs)))
        max_depth = None
    else:
        raise ValueError(stage)
    depth: Dict[int, int] = {}
    q = deque()
    for r in roots:
        v = outs[r] >> 1
        if v not in depth:
            depth[v] = 1
            q.append(v)
    while q:
        v = q.popleft()
        d = depth[v]
        if max_depth is not None and d >= max_depth:
            continue
        fi = _fanins(net, v)
        if fi is None:
            continue
        for lit in fi:
            u = lit >> 1
            if u not in depth:
                depth[u] = d + 1
                q.append(u)
    keep = sorted(v for v in depth if v != 0)  # drop constant node
    local = {v: i for i, v in enumerate(keep)}
    nodes = []
    for v in keep:
        fi = _fanins(net, v)
        inside = fi is not None and all((lit >> 1) in local or (lit >> 1) == 0 for lit in fi)
        if fi is None or not inside:
            nodes.append({"var": v, "kind": "pi", "fanins": []})
        else:
            nodes.append({"var": v, "kind": "and", "fanins": [(local[lit >> 1], lit & 1) for lit in fi if (lit >> 1) != 0]})
    pos = []
    for r in roots:
        lit = outs[r]
        if (lit >> 1) == 0:
            continue
        pos.append(len(nodes))
        nodes.append({"var": -1, "kind": "po", "fanins": [(local[lit >> 1], lit & 1)]})
    return {"nodes": nodes, "pos": pos, "stage": stage, "width": width}


# ----------------------------------------------------------------------------
# PPG analysis (Sec. 3.1)
# ----------------------------------------------------------------------------

def detect_ppg(net: Dict) -> str:
    """Booth (BP) vs simple (SP) partial products from the LSB-cone slice
    of support-size-2 nodes."""
    cone = extract_cone(net, "lsb")
    n = net["n_pi"] // 2
    nodes = cone["nodes"]
    supp: List[int] = [0] * len(nodes)
    slice_level: List[int] = [0] * len(nodes)
    max_level = 0
    same_operand_pair = False
    for i, nd in enumerate(nodes):
        if nd["kind"] == "pi":
            v = nd["var"]
            supp[i] = (1 << (v - 1)) if 1 <= v <= 2 * n else 0
            continue
        if nd["kind"] != "and":
            continue
        s = 0
        for j, _ in nd["fanins"]:
            s |= supp[j]
        supp[i] = s
        if bin(s).count("1") == 2:
            lvl = 1 + max((slice_level[j] for j, _ in nd["fanins"]), default=0)
            slice_level[i] = lvl
            max_level = max(max_level, lvl)
            lo = s & ((1 << n) - 1)
            if lo == 0 or lo == s:
                same_operand_pair = True
    return "BP" if (max_level >= 2 or same_operand_pair) else "SP"


# ----------------------------------------------------------------------------
# Word-level features: cut enumeration + NPN matching (Sec. 3.2, App. A)
# ----------------------------------------------------------------------------

_PROJ = (0xAA, 0xCC, 0xF0)


@lru_cache(maxsize=None)
def _remap(mapping: Tuple[int, ...]) -> Tuple[int, ...]:
    """Table translating an 8-bit truth table over len(mapping) ordered inputs
    to the positions given by mapping (inputs keep their relative order)."""
    table = []
    for tt in range(256):
        new = 0
        for x in range(8):
            src = 0
            for i, p in enumerate(mapping):
                if (x >> p) & 1:
                    src |= 1 << i
            if (tt >> src) & 1:
                new |= 1 << x
        table.append(new)
    return tuple(table)


def _npn_sets():
    def tt_of(fn, k):
        t = 0
        for x in range(8):
            bits = [(x >> i) & 1 for i in range(3)]
            if fn(*bits[:k]):
                t |= 1 << x
        return t

    xor2 = {tt_of(lambda a, b: a ^ b, 2), tt_of(lambda a, b: 1 - (a ^ b), 2)}
    xor3 = {tt_of(lambda a, b, c: a ^ b ^ c, 3), tt_of(lambda a, b, c: 1 - (a ^ b ^ c), 3)}
    and2 = set()
    for na, nb, no in product((0, 1), repeat=3):
        and2.add(tt_of(lambda a, b: ((a ^ na) & (b ^ nb)) ^ no, 2))
    maj3 = set()
    for na, nb, nc, no in product((0, 1), repeat=4):
        maj3.add(tt_of(lambda a, b, c: (1 if (a ^ na) + (b ^ nb) + (c ^ nc) >= 2 else 0) ^ no, 3))
    return frozenset(xor2), frozenset(xor3), frozenset(and2), frozenset(maj3)


XOR2_TT, XOR3_TT, AND2_TT, MAJ3_TT = _npn_sets()


def _enumerate_cuts(nodes: Sequence[Dict]) -> List[List[Tuple[Tuple[int, ...], int]]]:
    cuts: List[List[Tuple[Tuple[int, ...], int]]] = []
    for i, nd in enumerate(nodes):
        triv = ((i,), 0xAA)
        if nd["kind"] != "and" or len(nd["fanins"]) != 2:
            cuts.append([triv])
            continue
        (f0, i0), (f1, i1) = nd["fanins"]
        m0 = 0xFF if i0 else 0
        m1 = 0xFF if i1 else 0
        seen: Dict[Tuple[int, ...], int] = {}
        for l0, t0 in cuts[f0]:
            for l1, t1 in cuts[f1]:
                if l0 == l1:
                    leaves = l0
                else:
                    s = set(l0)
                    s.update(l1)
                    if len(s) > 3:
                        continue
                    leaves = tuple(sorted(s))
                if leaves in seen:
                    continue
                if leaves != l0:
                    t0m = _remap(tuple(leaves.index(x) for x in l0))[t0]
                else:
                    t0m = t0
                if leaves != l1:
                    t1m = _remap(tuple(leaves.index(x) for x in l1))[t1]
                else:
                    t1m = t1
                seen[leaves] = (t0m ^ m0) & (t1m ^ m1)
        found = sorted(seen.items(), key=lambda kv: len(kv[0]))[:MAX_CUTS]
        cuts.append([triv] + found)
    return cuts


def _covered(nodes: Sequence[Dict], root: int, leaves: Set[int]) -> Set[int]:
    out: Set[int] = set()
    stack = [root]
    while stack:
        v = stack.pop()
        if v in out or v in leaves:
            continue
        out.add(v)
        stack.extend(j for j, _ in nodes[v]["fanins"])
    return out


def word_level_annotation(cone: Dict) -> Dict[str, Set[int]]:
    nodes = cone["nodes"]
    cuts = _enumerate_cuts(nodes)
    fanouts: List[List[int]] = [[] for _ in nodes]
    for i, nd in enumerate(nodes):
        for j, _ in nd["fanins"]:
            fanouts[j].append(i)
    by_leaves: Dict[Tuple[int, ...], Dict[str, List[int]]] = {}
    xor_roots: Set[int] = set()
    maj3_roots: Set[int] = set()
    for i, nd in enumerate(nodes):
        if nd["kind"] != "and":
            continue
        for leaves, tt in cuts[i][1:]:
            k = len(leaves)
            if k == 2:
                if tt in XOR2_TT:
                    kind = "xor"
                elif tt in AND2_TT:
                    kind = "and2"
                else:
                    continue
            elif k == 3:
                if tt in XOR3_TT:
                    kind = "xor"
                elif tt in MAJ3_TT:
                    kind = "maj"
                else:
                    continue
            else:
                continue
            by_leaves.setdefault(leaves, {}).setdefault(kind, []).append(i)
            if kind == "xor":
                xor_roots.add(i)
            elif kind == "maj":
                maj3_roots.add(i)
    ha: Set[int] = set()
    fa: Set[int] = set()
    maj_roots: Set[int] = set(maj3_roots)
    xor_cover: Dict[int, Set[int]] = {}
    for leaves, groups in by_leaves.items():
        lv = set(leaves)
        if len(leaves) == 3 and "xor" in groups and "maj" in groups:
            for r in groups["xor"] + groups["maj"]:
                fa |= _covered(nodes, r, lv)
        elif len(leaves) == 2 and "xor" in groups and "and2" in groups:
            for s in groups["xor"]:
                inner = _covered(nodes, s, lv)
                xor_cover[s] = inner
                for c in groups["and2"]:
                    # A carry must be a separate signal: not an internal node
                    # of the XOR implementation unless it also feeds other logic.
                    if c in inner and all(o in inner for o in fanouts[c]):
                        continue
                    ha |= inner | {c}
                    maj_roots.add(c)
    xor_nodes: Set[int] = set()
    for r in xor_roots:
        if r in ha or r in fa:
            continue
        leaves_r = None
        for leaves, tt in cuts[r][1:]:
            if len(leaves) >= 2 and (tt in XOR2_TT or tt in XOR3_TT):
                leaves_r = set(leaves)
                break
        xor_nodes |= _covered(nodes, r, leaves_r) if leaves_r else {r}
    xor_nodes -= ha | fa
    and_nodes = {i for i, nd in enumerate(nodes) if nd["kind"] == "and"} - ha - fa - xor_nodes
    return {"ha": ha, "fa": fa, "xor": xor_nodes, "and": and_nodes, "maj_root": maj_roots, "xor_root": xor_roots}


# ----------------------------------------------------------------------------
# graph features
# ----------------------------------------------------------------------------

def _clustering(n: int, edges: Sequence[Tuple[int, int]]) -> float:
    nbr: List[Set[int]] = [set() for _ in range(n)]
    for s, d in edges:
        if s != d:
            nbr[s].add(d)
            nbr[d].add(s)
    total = 0.0
    for v in range(n):
        k = len(nbr[v])
        if k < 2:
            continue
        nb = nbr[v]
        links = sum(1 for u in nb for w in nbr[u] if w in nb) / 2
        total += links / (k * (k - 1) / 2)
    return total / max(1, n)


def graph_features(cone: Dict, use_word_features: bool) -> Dict:
    """Node feature matrix (uint8, row-major), directed edges and graph stats."""
    nodes = cone["nodes"]
    n = len(nodes)
    src = array("i")
    dst = array("i")
    for i, nd in enumerate(nodes):
        for j, _ in nd["fanins"]:
            src.append(j)
            dst.append(i)
    ann = word_level_annotation(cone) if use_word_features else None
    dim = WORD_DIM if use_word_features else BASIC_DIM
    x = bytearray(n * dim)
    for i, nd in enumerate(nodes):
        o = i * dim
        fi = nd["fanins"]
        x[o] = fi[0][1] if len(fi) > 0 else 0
        x[o + 1] = fi[1][1] if len(fi) > 1 else 0
        kind = nd["kind"]
        x[o + 2] = kind == "pi"
        x[o + 3] = kind == "po"
        x[o + 4] = kind == "and"
        if use_word_features:
            x[o + 5] = i in ann["ha"]
            x[o + 6] = i in ann["fa"]
            x[o + 7] = i in ann["xor"]
            x[o + 8] = i in ann["and"]
            x[o + 9] = i in ann["maj_root"]
            x[o + 10] = i in ann["xor_root"]
    n_in = sum(1 for nd in nodes if nd["kind"] == "pi")
    n_gate = sum(1 for nd in nodes if nd["kind"] == "and")
    e = len(src)
    edges = list(zip(src, dst))
    density = e / max(1.0, n * (n - 1))
    clust = _clustering(n, edges)
    avg_deg = 2.0 * e / max(1, n)
    outdeg = [0] * n
    for s in src:
        outdeg[s] += 1
    in_fanout = [outdeg[i] for i, nd in enumerate(nodes) if nd["kind"] == "pi"]
    return {
        "n": n,
        "dim": dim,
        "x": bytes(x),
        "src": src,
        "dst": dst,
        "n_inputs": n_in,
        "n_gates": n_gate,
        # Table 2 graph-level structure features, scaled to O(1):
        # input count, gate count, density, clustering coefficient
        "stats": [
            math.log1p(n_in) / 8.0,
            math.log1p(n_gate) / 10.0,
            -math.log10(density + 1e-12) / 6.0,
            clust,
        ],
        # Eq. 7 summaries: f_graph = (density, clustering, average degree),
        # f_fan = fan-in statistics of the cut (cut input count, mean input fan-out)
        "f_graph": [-math.log10(density + 1e-12) / 6.0, clust, avg_deg / 4.0],
        "f_fan": [math.log1p(n_in) / 8.0, (sum(in_fanout) / max(1, len(in_fanout))) / 4.0],
    }


def featurize(rec: Dict, use_cones: bool = True, use_word_features: bool = True) -> Dict:
    """Features for one benchmark record (netlist in rec["netlist"])."""
    net = rec["netlist"]
    width = net["n_pi"] // 2
    levels = logic_levels(net)
    depth = max(levels[o >> 1] for o in net["outputs"])
    if use_cones:
        ppa_graph = graph_features(extract_cone(net, "lsb"), use_word_features)
        fsa_graph = graph_features(extract_cone(net, "msb"), use_word_features)
    else:
        full = graph_features(extract_cone(net, "full"), use_word_features)
        ppa_graph = fsa_graph = full
    out = {
        "case_id": rec["case_id"],
        "width": width,
        "optimize": rec["optimize"],
        "ppg_analysis": detect_ppg(net),
        "ppa_graph": ppa_graph,
        "fsa_graph": fsa_graph,
        "shared_graph": not use_cones,
        "f_level": depth / (2.0 * width),
    }
    for key in ("ppg", "ppa", "fsa"):
        if key in rec:
            out[key] = rec[key]
    return out
