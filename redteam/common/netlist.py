"""Netlist utilities used by the brute-force and motif shortcuts.

Only the netlist (ops, fanins, outputs and primary-input names) is used here:
no label fields and no internal node names.
"""

from __future__ import annotations

import random
from typing import Dict, List, Sequence, Tuple


def topo_order(nodes: Sequence[Dict]) -> List[int]:
    n = len(nodes)
    indeg = [0] * n
    fanouts: List[List[int]] = [[] for _ in range(n)]
    for node in nodes:
        for src in node.get("fanins", []):
            indeg[node["id"]] += 1
            fanouts[src].append(node["id"])
    order = [i for i in range(n) if indeg[i] == 0]
    head = 0
    while head < len(order):
        i = order[head]
        head += 1
        for j in fanouts[i]:
            indeg[j] -= 1
            if indeg[j] == 0:
                order.append(j)
    return order


def random_vectors(width: int, k: int, seed: int = 1234) -> Tuple[List[int], List[int]]:
    """k random (a, b) operand pairs packed bit-parallel: per input bit, a k-bit mask."""
    rng = random.Random(seed * 1000 + width)
    a_vals = [rng.getrandbits(width) for _ in range(k)]
    b_vals = [rng.getrandbits(width) for _ in range(k)]
    a_masks = [sum(((a >> i) & 1) << t for t, a in enumerate(a_vals)) for i in range(width)]
    b_masks = [sum(((b >> i) & 1) << t for t, b in enumerate(b_vals)) for i in range(width)]
    return a_masks, b_masks


def simulate(circuit: Dict, a_masks: List[int], b_masks: List[int], k: int) -> Tuple[int, ...]:
    nodes = circuit["nodes"]
    full = (1 << k) - 1
    val = [0] * len(nodes)
    for i in topo_order(nodes):
        node = nodes[i]
        op = node["op"]
        f = node.get("fanins", [])
        if op == "PI":
            name = str(node.get("role", ""))
            idx = int(name[1:])
            val[i] = a_masks[idx] if name.startswith("a") else b_masks[idx]
        elif op == "CONST0":
            val[i] = 0
        elif op == "AND":
            v = full
            for s in f:
                v &= val[s]
            val[i] = v
        elif op == "XOR":
            v = 0
            for s in f:
                v ^= val[s]
            val[i] = v
        elif op == "MAJ":
            x, y, z = (val[s] for s in f)
            val[i] = (x & y) | (x & z) | (y & z)
        else:
            val[i] = 0
        inv = node.get("inv") or []
        # inversion bits are always zero in this benchmark; honour them anyway
        if any(inv):
            raise ValueError("inverted edges not supported")
    return tuple(val[o] for o in circuit["outputs"])


def motif_counts(circuit: Dict) -> Dict[str, float]:
    """Counts of local structural motifs, normalised by the output count."""
    nodes = circuit["nodes"]
    const = {n["id"] for n in nodes if n["op"] == "CONST0"}
    n_out = max(1, len(circuit["outputs"]))
    c = {"xor_zero": 0, "and_dup": 0, "maj_dup": 0, "and": 0, "xor": 0, "maj": 0, "nodes": len(nodes)}
    for n in nodes:
        f = n.get("fanins", [])
        if n["op"] == "XOR":
            c["xor"] += 1
            if any(s in const for s in f):
                c["xor_zero"] += 1
        elif n["op"] == "AND":
            c["and"] += 1
            if len(f) == 2 and f[0] == f[1]:
                c["and_dup"] += 1
        elif n["op"] == "MAJ":
            c["maj"] += 1
            if len(set(f)) == 1:
                c["maj_dup"] += 1
    return {k: v / n_out for k, v in c.items()}
