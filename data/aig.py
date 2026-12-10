"""AIGER reading/writing and benchmark loading (method-agnostic).

Benchmark files are xz-compressed JSON lines (data/benchmark/<split>.jsonl.xz).  Each record holds one
optimized multiplier netlist as base64-encoded binary AIGER plus public
metadata:

    {"case_id": str, "width": int, "optimize": "dc2" | "resyn3", "aig": str,
     # training split only:
     "ppg": str, "ppa": str, "fsa": str}

The netlist has 2*width primary inputs (operand a = inputs 0..width-1, LSB
first, then operand b) and 2*width primary outputs (product bits, LSB first).
It carries no names, comments or other annotations.
"""

from __future__ import annotations

import base64
import lzma
import json
from pathlib import Path
from typing import Dict, Iterator, List, Sequence, Tuple

PPG_LABELS = ["SP", "BP"]
PPA_LABELS = ["AR", "WT", "DT", "4to2", "CWT"]
FSA_LABELS = ["RC", "CK", "CL", "SE", "BK", "SK", "KS", "LF", "HCA"]
TREE_FSA = ["BK", "SK", "KS", "LF", "HCA"]
NON_TREE_FSA = ["RC", "CK", "CL", "SE"]
OPTIMIZATIONS = ["dc2", "resyn3"]

BENCHMARK_DIR = Path(__file__).resolve().parent / "benchmark"


def _read_varint(data: bytes, pos: int) -> Tuple[int, int]:
    value, shift = 0, 0
    while True:
        byte = data[pos]
        pos += 1
        value |= (byte & 0x7F) << shift
        if not byte & 0x80:
            return value, pos
        shift += 7


def _write_varint(value: int, out: bytearray) -> None:
    while value >= 0x80:
        out.append((value & 0x7F) | 0x80)
        value >>= 7
    out.append(value)


def decode_aiger(data: bytes) -> Dict:
    """Parse combinational AIGER (binary 'aig' or ASCII 'aag').

    Returns {"n_pi", "ands": [(lit0, lit1), ...], "outputs": [lit, ...]} where
    variable v has literal 2v (+1 if complemented), var 0 is constant false,
    vars 1..n_pi are inputs and var n_pi+1+k is the k-th AND node.
    """
    nl = data.index(b"\n")
    header = data[:nl].decode().split()
    fmt, M, I, L, O, A = header[0], *map(int, header[1:6])
    if L != 0:
        raise ValueError("sequential AIGs are not supported")
    pos = nl + 1
    if fmt == "aag":
        lines = data[pos:].decode().splitlines()
        idx = I
        outputs = [int(x) for x in lines[idx : idx + O]]
        idx += O
        raw = []
        for line in lines[idx : idx + A]:
            lhs, r0, r1 = map(int, line.split())
            raw.append((lhs, r0, r1))
        raw.sort()
        expect = 2 * (I + 1)
        ands = []
        for lhs, r0, r1 in raw:
            if lhs != expect:
                raise ValueError("non-canonical aag variable numbering")
            ands.append((min(r0, r1), max(r0, r1)))
            expect += 2
        return {"n_pi": I, "ands": ands, "outputs": outputs}
    if fmt != "aig":
        raise ValueError(f"unknown AIGER format {fmt!r}")
    outputs = []
    for _ in range(O):
        e = data.index(b"\n", pos)
        outputs.append(int(data[pos:e]))
        pos = e + 1
    ands: List[Tuple[int, int]] = []
    for k in range(A):
        lhs = 2 * (I + 1 + k)
        d0, pos = _read_varint(data, pos)
        d1, pos = _read_varint(data, pos)
        r0 = lhs - d0
        r1 = r0 - d1
        ands.append((r1, r0))
    return {"n_pi": I, "ands": ands, "outputs": outputs}


def encode_aiger(n_pi: int, ands: Sequence[Tuple[int, int]], outputs: Sequence[int]) -> bytes:
    """Canonical binary AIGER without symbols or comments."""
    M = n_pi + len(ands)
    out = bytearray(f"aig {M} {n_pi} 0 {len(outputs)} {len(ands)}\n".encode())
    for o in outputs:
        out += f"{o}\n".encode()
    for k, (a, b) in enumerate(ands):
        lhs = 2 * (n_pi + 1 + k)
        r0, r1 = max(a, b), min(a, b)
        if not (lhs > r0 >= r1):
            raise ValueError("AND nodes must be topologically ordered")
        _write_varint(lhs - r0, out)
        _write_varint(r0 - r1, out)
    return bytes(out)


def iter_cases(path: str | Path) -> Iterator[Dict]:
    """Yield benchmark records with the netlist decoded under key "netlist"."""
    with lzma.open(path, "rt") as f:
        for line in f:
            if not line.strip():
                continue
            rec = json.loads(line)
            rec["netlist"] = decode_aiger(base64.b64decode(rec.pop("aig")))
            yield rec


def iter_split(split: str, root: str | Path | None = None) -> Iterator[Dict]:
    """Stream 'train' (labeled), 'dev' or 'test' (unlabeled) cases one at a time.

    Prefer this over load_split for the large splits: a decoded 128-bit
    netlist holds ~10^5 Python tuples, so materialising a whole split costs GBs."""
    base = Path(root) if root is not None else BENCHMARK_DIR
    return iter_cases(base / f"{split}.jsonl.xz")


def load_split(split: str, root: str | Path | None = None) -> List[Dict]:
    """Load 'train' (labeled), 'dev' or 'test' (unlabeled) cases."""
    return list(iter_split(split, root))
