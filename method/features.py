"""Critical cone extraction and word-level feature encoding for ReVEAL."""

from __future__ import annotations

from collections import defaultdict, deque
import math
from typing import Dict, Iterable, List, Sequence, Set, Tuple


def _fanin(nodes: Sequence[Dict], roots: Sequence[int], max_depth: int | None = None) -> Set[int]:
    seen: Set[int] = set()
    q = deque((r, 0) for r in roots)
    while q:
        node_id, depth = q.popleft()
        if node_id in seen:
            continue
        seen.add(node_id)
        if max_depth is not None and depth >= max_depth:
            continue
        for parent in nodes[node_id].get("fanins", []):
            q.append((parent, depth + 1))
    return seen


def extract_cone(circuit: Dict, stage: str, lsb_count: int = 8) -> Dict:
    nodes = circuit["nodes"]
    outputs = circuit["outputs"]
    width = int(circuit["width"])
    if stage == "lsb":
        roots = outputs[: min(lsb_count, len(outputs))]
        keep = _fanin(nodes, roots)
    elif stage == "msb":
        roots = outputs[max(0, len(outputs) - lsb_count) :]
        k = 5 + 2 * int(math.log2(max(width, 2)))
        keep = _fanin(nodes, roots, max_depth=k)
    else:
        roots = outputs
        keep = _fanin(nodes, roots)

    id_map = {old: new for new, old in enumerate(sorted(keep))}
    cone_nodes = []
    for old in sorted(keep):
        node = nodes[old]
        cone_nodes.append(
            {
                "id": id_map[old],
                "orig_id": old,
                "op": node["op"],
                "fanins": [id_map[x] for x in node.get("fanins", []) if x in id_map],
                "inv": node.get("inv", [0] * len(node.get("fanins", []))),
                "role": node.get("role", ""),
            }
        )
    cone_outputs = [id_map[x] for x in roots if x in id_map]
    return {"nodes": cone_nodes, "outputs": cone_outputs, "stage": stage, "width": width}


def _support_sets(nodes: Sequence[Dict]) -> List[Set[int]]:
    supports: List[Set[int]] = [set() for _ in nodes]
    for node in nodes:
        if node["op"] == "PI":
            supports[node["id"]] = {node["id"]}
        else:
            s: Set[int] = set()
            for p in node.get("fanins", []):
                s |= supports[p]
            supports[node["id"]] = s
    return supports


def _levels(nodes: Sequence[Dict]) -> List[int]:
    levels = [0] * len(nodes)
    for node in nodes:
        levels[node["id"]] = 0 if not node.get("fanins") else 1 + max(levels[p] for p in node["fanins"])
    return levels


def detect_ppg(circuit: Dict) -> str:
    cone = extract_cone(circuit, "lsb")
    for node in cone["nodes"]:
        fanins = node.get("fanins", [])
        if node["op"] != "XOR" or len(fanins) != 2:
            continue
        parents = [cone["nodes"][p] for p in fanins]
        has_multiplier_pi = any(p["op"] == "PI" and str(p.get("role", "")).startswith("b") for p in parents)
        all_multiplier_or_boundary = all(
            (p["op"] == "PI" and str(p.get("role", "")).startswith("b")) or p["op"] == "CONST0"
            for p in parents
        )
        if has_multiplier_pi and all_multiplier_or_boundary:
            return "BP"
    return "SP"


def _primitive_flags(nodes: Sequence[Dict]) -> Tuple[Set[int], Set[int], Set[int], Set[int], Set[int]]:
    xor_roots, maj_roots = set(), set()
    for node in nodes:
        if node["op"] == "XOR" and 2 <= len(node.get("fanins", [])) <= 3:
            xor_roots.add(node["id"])
        if node["op"] == "MAJ" and len(node.get("fanins", [])) == 3:
            maj_roots.add(node["id"])
        if node["op"] == "AND" and len(node.get("fanins", [])) == 2:
            # AND is MAJ2-equivalent for HA carry.
            maj_roots.add(node["id"])

    by_inputs: Dict[Tuple[int, ...], Dict[str, List[int]]] = defaultdict(lambda: {"xor": [], "maj": []})
    for idx in xor_roots:
        by_inputs[tuple(sorted(nodes[idx].get("fanins", [])))]["xor"].append(idx)
    for idx in maj_roots:
        by_inputs[tuple(sorted(nodes[idx].get("fanins", [])))]["maj"].append(idx)

    ha_nodes, fa_nodes = set(), set()
    for inputs, groups in by_inputs.items():
        if groups["xor"] and groups["maj"]:
            covered = set(groups["xor"] + groups["maj"])
            if len(inputs) == 2:
                ha_nodes |= covered
            elif len(inputs) == 3:
                fa_nodes |= covered
    xor_remaining = xor_roots - ha_nodes - fa_nodes
    and_remaining = {n["id"] for n in nodes if n["op"] == "AND"} - ha_nodes - fa_nodes
    return ha_nodes, fa_nodes, xor_remaining, and_remaining, maj_roots


def graph_features(cone: Dict, use_word_features: bool = True) -> Dict:
    nodes = cone["nodes"]
    n = len(nodes)
    edges: List[Tuple[int, int]] = []
    indeg = [0] * n
    outdeg = [0] * n
    for node in nodes:
        for src in node.get("fanins", []):
            edges.append((src, node["id"]))
            outdeg[src] += 1
            indeg[node["id"]] += 1
    ha, fa, xor_rem, and_rem, maj_roots = _primitive_flags(nodes) if use_word_features else (set(), set(), set(), set(), set())
    outputs = set(cone.get("outputs", []))
    levels = _levels(nodes)
    supports = _support_sets(nodes)
    x = []
    for node in nodes:
        idx = node["id"]
        fanins = node.get("fanins", [])
        inv = node.get("inv", [0, 0])
        row = [
            1.0 if node["op"] == "PI" else 0.0,
            1.0 if idx in outputs else 0.0,
            1.0 if node["op"] not in {"PI", "CONST0"} and idx not in outputs else 0.0,
            float(inv[0]) if len(inv) > 0 else 0.0,
            float(inv[1]) if len(inv) > 1 else 0.0,
            1.0 if use_word_features and idx in ha else 0.0,
            1.0 if use_word_features and idx in fa else 0.0,
            1.0 if use_word_features and idx in xor_rem else 0.0,
            1.0 if use_word_features and idx in and_rem else 0.0,
            1.0 if use_word_features and idx in maj_roots else 0.0,
            1.0 if use_word_features and node["op"] == "XOR" else 0.0,
            min(levels[idx] / 32.0, 1.0),
            min(len(supports[idx]) / 16.0, 1.0),
            min(indeg[idx] / 4.0, 1.0),
            min(outdeg[idx] / 8.0, 1.0),
        ]
        x.append(row)
    density = len(edges) / max(1.0, n * max(n - 1, 1))
    avg_degree = sum(indeg) / max(1, n)
    clustering_proxy = sum(1 for d in outdeg if d > 1) / max(1, n)
    support_sizes = [len(s) for s in supports]
    mean_support = sum(support_sizes) / max(1, n)
    wide_support_frac = sum(1 for s in support_sizes if s >= 4) / max(1, n)
    mean_level = sum(levels) / max(1, n)
    fanout_branch_frac = sum(1 for d in outdeg if d >= 2) / max(1, n)
    pi_frac = sum(1 for z in nodes if z["op"] == "PI") / max(1, n)
    op_frac = {
        op: sum(1 for z in nodes if z["op"] == op) / max(1, n)
        for op in ["AND", "XOR", "MAJ", "CONST0"]
    }
    outdeg_hist = [sum(1 for d in outdeg if d == bucket) / max(1, n) for bucket in [0, 1, 2, 3]]
    high_fanout_frac = sum(1 for d in outdeg if d >= 4) / max(1, n)
    indeg_hist = [sum(1 for d in indeg if d == bucket) / max(1, n) for bucket in [0, 1, 2, 3]]
    low_level_frac = sum(1 for level in levels if level <= 4) / max(1, n)
    mid_level_frac = sum(1 for level in levels if 5 <= level <= 12) / max(1, n)
    high_level_frac = sum(1 for level in levels if level > 12) / max(1, n)
    graph_attr = [
        len([z for z in nodes if z["op"] == "PI"]) / 64.0,
        n / 2000.0,
        density,
        clustering_proxy,
        avg_degree / 4.0,
        max(levels) / 64.0,
        pi_frac,
        len(ha) / max(1, n),
        len(fa) / max(1, n),
        len(xor_rem) / max(1, n),
        len(and_rem) / max(1, n),
        len(maj_roots) / max(1, n),
        mean_support / 32.0,
        wide_support_frac,
        mean_level / 64.0,
        fanout_branch_frac,
        op_frac["AND"],
        op_frac["XOR"],
        op_frac["MAJ"],
        op_frac["CONST0"],
        *outdeg_hist,
        high_fanout_frac,
        *indeg_hist,
        low_level_frac,
        mid_level_frac,
        high_level_frac,
    ]
    return {"x": x, "edges": edges, "graph_attr": graph_attr, "max_level": max(levels) if levels else 0}


def featurize_circuit(circuit: Dict, use_cones: bool = True, use_word_features: bool = True) -> Dict:
    lsb_cone = extract_cone(circuit, "lsb" if use_cones else "full")
    msb_cone = extract_cone(circuit, "msb" if use_cones else "full")
    return {
        "arch": f"{circuit['ppg']}_{circuit['ppa']}_{circuit['fsa']}",
        "ppg": detect_ppg(circuit),
        "true_ppg": circuit["ppg"],
        "ppa": circuit["ppa"],
        "fsa": circuit["fsa"],
        "width": circuit["width"],
        "optimize": circuit.get("optimize", ""),
        "ppa_graph": graph_features(lsb_cone, use_word_features),
        "fsa_graph": graph_features(msb_cone, use_word_features),
    }
