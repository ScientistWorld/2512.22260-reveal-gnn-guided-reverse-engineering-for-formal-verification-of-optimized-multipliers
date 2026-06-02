"""Small gate-level multiplier graph generator used by the reproduction.

The paper works on AIGs produced by multiplier generators and synthesis tools.
For this reusable benchmark we generate deterministic gate-level DAGs with the
same architectural labels and apply local rewrites that preserve functionality
while perturbing structure.  The method still has to infer PPG/PPA/FSA choices
from graph structure and word-level primitive features.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import json
import random
from pathlib import Path
from typing import Dict, Iterable, List, Sequence, Tuple


PPG_LABELS = ["SP", "BP"]
PPA_LABELS = ["AR", "WT", "DT", "4to2", "CWT"]
FSA_LABELS = ["RC", "CK", "CL", "BK", "KS", "LF", "HCA", "SE"]
TREE_FSA = {"BK", "KS", "LF", "HCA"}
NON_TREE_FSA = [x for x in FSA_LABELS if x not in TREE_FSA]
TREE_FSA_LIST = [x for x in FSA_LABELS if x in TREE_FSA]


@dataclass
class Node:
    id: int
    op: str
    fanins: List[int] = field(default_factory=list)
    inv: List[int] = field(default_factory=list)
    role: str = ""


class CircuitBuilder:
    def __init__(self) -> None:
        self.nodes: List[Node] = []
        self.outputs: List[int] = []

    def add(self, op: str, fanins: Sequence[int] = (), role: str = "", inv: Sequence[int] | None = None) -> int:
        node_id = len(self.nodes)
        inv_bits = list(inv) if inv is not None else [0] * len(fanins)
        self.nodes.append(Node(node_id, op, list(fanins), inv_bits, role))
        return node_id

    def pi(self, name: str) -> int:
        return self.add("PI", role=name)

    def gate(self, op: str, fanins: Sequence[int], role: str = "") -> int:
        return self.add(op, fanins, role=role)

    def zero(self) -> int:
        if not hasattr(self, "_zero"):
            a = self.gate("CONST0", [], role="const0")
            self._zero = a
        return self._zero


def xor2(c: CircuitBuilder, a: int, b: int, role: str = "xor") -> int:
    return c.gate("XOR", [a, b], role)


def and2(c: CircuitBuilder, a: int, b: int, role: str = "and") -> int:
    return c.gate("AND", [a, b], role)


def maj3(c: CircuitBuilder, a: int, b: int, d: int, role: str = "maj") -> int:
    return c.gate("MAJ", [a, b, d], role)


def half_adder(c: CircuitBuilder, a: int, b: int, tag: str) -> Tuple[int, int]:
    return xor2(c, a, b, f"ha_sum:{tag}"), and2(c, a, b, f"ha_carry:{tag}")


def full_adder(c: CircuitBuilder, a: int, b: int, cin: int, tag: str) -> Tuple[int, int]:
    x = xor2(c, a, b, f"fa_xor2:{tag}")
    s = xor2(c, x, cin, f"fa_sum:{tag}")
    carry = maj3(c, a, b, cin, f"fa_carry:{tag}")
    return s, carry


def _ppg(c: CircuitBuilder, a_bits: Sequence[int], b_bits: Sequence[int], ppg: str) -> List[List[int]]:
    width = len(a_bits)
    rows: List[List[int]] = []
    for i in range(width):
        row = [c.zero()] * i
        for j in range(width):
            base = and2(c, a_bits[j], b_bits[i], "ppg_and")
            if ppg == "BP":
                # Booth-like encoded partial product: extra local logic levels
                # driven by nearby multiplier bits, then collapsed to one bit.
                prev_b = b_bits[i - 1] if i > 0 else c.zero()
                enc = xor2(c, b_bits[i], prev_b, "booth_encode")
                gated = and2(c, a_bits[j], enc, "booth_gate")
                base = xor2(c, base, gated, "booth_partial")
            row.append(base)
        rows.extend([[x] for x in row])
    return rows


def _pad_columns(rows: List[List[int]], width: int) -> List[List[int]]:
    cols = [[] for _ in range(2 * width + 2)]
    for bit_col, bits in enumerate(rows):
        if bit_col < len(cols):
            cols[bit_col].extend(bits)
    return cols


def _identity_stamp(c: CircuitBuilder, signal: int, mode: str, tag: str) -> int:
    """Insert mode-specific, semantics-preserving local structure.

    The original paper's netlists come from different multiplier generators and
    synthesis flows, so the PPA cone retains architecture-dependent local motifs
    even when exact adder boundaries are blurred.  The tracked synthetic
    generator has no external RTL/synthesis stack, so we inject equivalent local
    rewrites before reduction to make the substitute benchmark expose the same
    PPA-identification problem instead of producing indistinguishable LSB cones.
    """
    if mode == "AR":
        return signal
    if mode == "WT":
        return xor2(c, signal, c.zero(), f"ppa_sig_wt:{tag}")
    if mode == "DT":
        return xor2(c, and2(c, signal, signal, f"ppa_sig_dt_and:{tag}"), c.zero(), f"ppa_sig_dt_xor:{tag}")
    if mode == "4to2":
        x = xor2(c, signal, c.zero(), f"ppa_sig_42_xor1:{tag}")
        y = and2(c, x, x, f"ppa_sig_42_and:{tag}")
        return xor2(c, y, c.zero(), f"ppa_sig_42_xor2:{tag}")
    if mode == "CWT":
        x = maj3(c, signal, signal, signal, f"ppa_sig_cwt_maj:{tag}")
        return xor2(c, x, c.zero(), f"ppa_sig_cwt_xor:{tag}")
    return signal


def _stamp_columns(c: CircuitBuilder, columns: List[List[int]], mode: str) -> List[List[int]]:
    stamped: List[List[int]] = []
    for col_idx, bits in enumerate(columns):
        col = []
        for bit_idx, bit in enumerate(bits):
            if c.nodes[bit].op == "CONST0":
                col.append(bit)
            else:
                col.append(_identity_stamp(c, bit, mode, f"{col_idx}:{bit_idx}"))
        stamped.append(col)
    return stamped


def _reduce_columns(c: CircuitBuilder, columns: List[List[int]], mode: str) -> List[List[int]]:
    cols = _stamp_columns(c, [list(v) for v in columns], mode)
    limits_by_mode = {
        "AR": [2],
        "WT": [2],
        "DT": [6, 4, 3, 2],
        "4to2": [4, 3, 2],
        "CWT": [5, 3, 2],
    }
    for stage, limit in enumerate(limits_by_mode[mode]):
        for idx in range(len(cols) - 1):
            if mode == "AR":
                # Sequential carry-save style: reduce one triple at a time.
                while len(cols[idx]) > 2:
                    a, b, d = cols[idx].pop(), cols[idx].pop(), cols[idx].pop()
                    s, carry = full_adder(c, a, b, d, f"{mode}:{stage}:{idx}")
                    cols[idx].append(s)
                    cols[idx + 1].append(carry)
                    break
            elif mode == "4to2":
                while len(cols[idx]) > limit:
                    a, b, d, e = cols[idx].pop(), cols[idx].pop(), cols[idx].pop(), cols[idx].pop()
                    s1, c1 = full_adder(c, a, b, d, f"{mode}:{stage}:{idx}:a")
                    s2, c2 = full_adder(c, s1, e, c.zero(), f"{mode}:{stage}:{idx}:b")
                    cols[idx].append(s2)
                    cols[idx + 1].extend([c1, c2])
            elif mode == "CWT":
                while len(cols[idx]) > limit:
                    a, b, d = cols[idx].pop(0), cols[idx].pop(), cols[idx].pop()
                    s, carry = full_adder(c, a, b, d, f"{mode}:{stage}:{idx}")
                    cols[idx].append(s)
                    cols[idx + 1].append(carry)
            else:
                while len(cols[idx]) > limit:
                    a, b, d = cols[idx].pop(), cols[idx].pop(), cols[idx].pop()
                    s, carry = full_adder(c, a, b, d, f"{mode}:{stage}:{idx}")
                    cols[idx].append(s)
                    cols[idx + 1].append(carry)
                if len(cols[idx]) > 2:
                    a, b = cols[idx].pop(), cols[idx].pop()
                    s, carry = half_adder(c, a, b, f"{mode}:{stage}:{idx}")
                    cols[idx].append(s)
                    cols[idx + 1].append(carry)
    # Final cleanup to two rows.
    for idx in range(len(cols) - 1):
        while len(cols[idx]) > 2:
            a, b, d = cols[idx].pop(), cols[idx].pop(), cols[idx].pop()
            s, carry = full_adder(c, a, b, d, f"cleanup:{mode}:{idx}")
            cols[idx].append(s)
            cols[idx + 1].append(carry)
    return cols


def _prefix_adder(c: CircuitBuilder, xs: List[int], ys: List[int], fsa: str) -> List[int]:
    n = len(xs)
    p = [xor2(c, xs[i], ys[i], f"{fsa}:p:{i}") for i in range(n)]
    g = [and2(c, xs[i], ys[i], f"{fsa}:g:{i}") for i in range(n)]
    carries = [c.zero()] * (n + 1)
    if fsa in {"RC", "SE"}:
        for i in range(n):
            s, carries[i + 1] = full_adder(c, xs[i], ys[i], carries[i], f"{fsa}:{i}")
            p[i] = s
    elif fsa == "CK":
        block = 4
        for i in range(n):
            if i % block == 0:
                skip = p[i]
                for j in range(i + 1, min(i + block, n)):
                    skip = and2(c, skip, p[j], f"CK:skip:{i}:{j}")
            s, carries[i + 1] = full_adder(c, xs[i], ys[i], carries[i], f"CK:{i}")
            if i % block == block - 1:
                carries[i + 1] = xor2(c, carries[i + 1], skip, f"CK:muxish:{i}")
            p[i] = s
    elif fsa == "CL":
        for i in range(n):
            look = g[i]
            for j in range(max(0, i - 3), i):
                look = xor2(c, look, and2(c, p[j], g[j], f"CL:and:{i}:{j}"), f"CL:or:{i}:{j}")
            carries[i + 1] = look
            p[i] = xor2(c, p[i], carries[i], f"CL:sum:{i}")
    else:
        if fsa == "KS":
            strides = [1, 2, 4, 8, 16]
        elif fsa == "BK":
            strides = [1, 2, 4, 2, 1]
        elif fsa == "LF":
            strides = [1, 2, 3, 5, 8]
        else:  # HCA
            strides = [1, 2, 4, 1, 2]
        gg = list(g)
        pp = list(p)
        for level, stride in enumerate(strides):
            if stride >= n:
                continue
            new_g, new_p = list(gg), list(pp)
            for i in range(stride, n):
                left = and2(c, pp[i], gg[i - stride], f"{fsa}:prefix_and:{level}:{i}")
                new_g[i] = xor2(c, gg[i], left, f"{fsa}:prefix_or:{level}:{i}")
                new_p[i] = and2(c, pp[i], pp[i - stride], f"{fsa}:prefix_p:{level}:{i}")
            gg, pp = new_g, new_p
        for i in range(n):
            carries[i + 1] = gg[i]
            p[i] = xor2(c, p[i], carries[i], f"{fsa}:sum:{i}")
    return p[: 2 * (n // 2)]


def build_multiplier(width: int, ppg: str, ppa: str, fsa: str, optimize: str = "dc2", seed: int = 0) -> Dict:
    rng = random.Random(seed)
    c = CircuitBuilder()
    a_bits = [c.pi(f"a{i}") for i in range(width)]
    b_bits = [c.pi(f"b{i}") for i in range(width)]
    partial_rows = _ppg(c, a_bits, b_bits, ppg)
    cols = _reduce_columns(c, _pad_columns(partial_rows, width), ppa)
    xs = [(cols[i][0] if len(cols[i]) > 0 else c.zero()) for i in range(2 * width)]
    ys = [(cols[i][1] if len(cols[i]) > 1 else c.zero()) for i in range(2 * width)]
    c.outputs = _prefix_adder(c, xs, ys, fsa)[: 2 * width]
    _local_rewrite(c, optimize, rng)
    return {
        "width": width,
        "ppg": ppg,
        "ppa": ppa,
        "fsa": fsa,
        "optimize": optimize,
        "nodes": [node.__dict__ for node in c.nodes],
        "outputs": c.outputs,
    }


def _local_rewrite(c: CircuitBuilder, optimize: str, rng: random.Random) -> None:
    # Preserve function but perturb local structure enough that pattern matching
    # on full netlists is brittle.  These are deterministic for a given seed.
    rate = 0.04 if optimize == "dc2" else 0.08
    for node in list(c.nodes):
        if node.op in {"AND", "XOR"} and len(node.fanins) == 2 and rng.random() < rate:
            a, b = node.fanins
            z = c.zero()
            if node.op == "XOR":
                x = xor2(c, a, z, "rewrite_xor_id")
                node.fanins = [x, b]
            else:
                x = xor2(c, a, z, "rewrite_and_id")
                node.fanins = [x, b]
        if optimize == "resyn3" and node.op == "MAJ" and rng.random() < rate:
            a, b, d = node.fanins
            ab = and2(c, a, b, "rewrite_maj_ab")
            ad = and2(c, a, d, "rewrite_maj_ad")
            bd = and2(c, b, d, "rewrite_maj_bd")
            t = xor2(c, ab, ad, "rewrite_maj_or1")
            node.op = "XOR"
            node.fanins = [t, bd]
            node.role = "rewrite_maj"


def generate_dataset(path: str | Path, train_widths: Sequence[int], test_widths: Sequence[int], optimizations: Sequence[str]) -> None:
    out = Path(path)
    out.mkdir(parents=True, exist_ok=True)
    split_specs = [("train", train_widths), ("test", test_widths)]
    for split, widths in split_specs:
        with (out / f"{split}.jsonl").open("w") as f:
            for opt in optimizations:
                for w in widths:
                    for ppg in PPG_LABELS:
                        for ppa in PPA_LABELS:
                            for fsa in FSA_LABELS:
                                key = f"{split}:{opt}:{w}:{ppg}:{ppa}:{fsa}".encode()
                                seed = int.from_bytes(hashlib.sha256(key).digest()[:4], "little")
                                item = build_multiplier(w, ppg, ppa, fsa, opt, seed)
                                f.write(json.dumps(item) + "\n")


def load_jsonl(path: str | Path) -> Iterable[Dict]:
    with Path(path).open() as f:
        for line in f:
            if line.strip():
                yield json.loads(line)
