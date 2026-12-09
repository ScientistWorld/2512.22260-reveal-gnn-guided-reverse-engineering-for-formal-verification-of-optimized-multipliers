"""Gate-level multiplier generator for the hidden benchmark builder.

Builds unsigned N x N -> 2N multipliers directly as And-Inverter Graphs (AIGs)
from three architecture choices, mirroring public multiplier generators
(GenMul / Multgen):

  PPG  SP   simple AND array
       BP   radix-4 Booth encoding (unsigned, sign-extension constant trick)
  PPA  AR   array (row-by-row carry-save accumulation)
       WT   Wallace tree (greedy 3:2 / 2:2 per stage)
       DT   Dadda tree (minimal reductions to the Dadda height sequence)
       4to2 4:2 compressor tree (two chained full adders with horizontal carry)
       CWT  counter-based Wallace tree ((7,3) counters, then 3:2 counters)
  FSA  RC   ripple carry                CK  carry skip (4-bit blocks)
       CL   carry look-ahead (4-bit)    SE  serial prefix
       BK   Brent-Kung   SK  Sklansky   KS  Kogge-Stone
       LF   Ladner-Fischer              HCA Han-Carlson

Every gate is lowered to 2-input ANDs with complemented edges.  An
"implementation style" random stream picks among equivalent AIG
decompositions of XOR / MAJ / MUX gates and shuffles the order of bits inside
each column, so two instances of one architecture are structurally different
netlists before logic optimisation.  Every circuit is checked against a*b by
bit-parallel random simulation.

This file lives in eval/test/ because, together with the secret style seeds in
eval/test/, it regenerates the hidden test netlists.
"""

from __future__ import annotations

import random
from typing import Dict, List, Sequence, Tuple

PPG_LABELS = ["SP", "BP"]
PPA_LABELS = ["AR", "WT", "DT", "4to2", "CWT"]
FSA_LABELS = ["RC", "CK", "CL", "SE", "BK", "SK", "KS", "LF", "HCA"]
TREE_FSA = {"BK", "SK", "KS", "LF", "HCA"}

FALSE, TRUE = 0, 1


class Aig:
    """Structurally hashed AIG with constant propagation.

    Literals: 2*var + complement.  var 0 is constant false, vars 1..n_pi are
    primary inputs, the rest are AND nodes in creation (topological) order.
    """

    def __init__(self, n_pi: int, rng: random.Random, style: Dict[str, float]) -> None:
        self.n_pi = n_pi
        self.ands: List[Tuple[int, int]] = []
        self.table: Dict[Tuple[int, int], int] = {}
        self.rng = rng
        self.style = style
        self.outputs: List[int] = []

    def pi(self, idx: int) -> int:
        return 2 * (idx + 1)

    def AND(self, a: int, b: int) -> int:
        if a == FALSE or b == FALSE or a == (b ^ 1):
            return FALSE
        if a == TRUE:
            return b
        if b == TRUE or a == b:
            return a
        if a > b:
            a, b = b, a
        key = (a, b)
        lit = self.table.get(key)
        if lit is None:
            lit = 2 * (self.n_pi + 1 + len(self.ands))
            self.ands.append(key)
            self.table[key] = lit
        return lit

    def OR(self, a: int, b: int) -> int:
        return self.AND(a ^ 1, b ^ 1) ^ 1

    def XOR(self, a: int, b: int) -> int:
        if self.rng.random() < self.style["xor_sop"]:
            # (a & !b) | (!a & b)
            return self.OR(self.AND(a, b ^ 1), self.AND(a ^ 1, b))
        # (a | b) & !(a & b)
        return self.AND(self.OR(a, b), self.AND(a, b) ^ 1)

    def MUX(self, s: int, x: int, y: int) -> int:
        """s ? x : y"""
        if self.rng.random() < self.style["mux_sop"]:
            return self.OR(self.AND(s, x), self.AND(s ^ 1, y))
        return self.AND(self.OR(s ^ 1, x), self.OR(s, y))

    def MAJ(self, a: int, b: int, c: int, xab: int | None = None, allow_xor_form: bool = True) -> int:
        r = self.rng.random()
        w = self.style
        if allow_xor_form and xab is not None and r < w["maj_xor"]:
            return self.OR(self.AND(a, b), self.AND(c, xab))
        if r < w["maj_xor"] + (1.0 - w["maj_xor"]) * w["maj_or"]:
            return self.OR(self.AND(a, b), self.AND(c, self.OR(a, b)))
        return self.OR(self.OR(self.AND(a, b), self.AND(a, c)), self.AND(b, c))

    def HA(self, a: int, b: int) -> Tuple[int, int]:
        return self.XOR(a, b), self.AND(a, b)

    def FA(self, a: int, b: int, c: int, allow_xor_form: bool = True) -> Tuple[int, int]:
        x = self.XOR(a, b)
        return self.XOR(x, c), self.MAJ(a, b, c, x, allow_xor_form)


def random_style(rng: random.Random) -> Dict[str, float]:
    return {
        "xor_sop": rng.uniform(0.0, 1.0),
        "mux_sop": rng.uniform(0.0, 1.0),
        "maj_xor": rng.uniform(0.0, 0.8),
        "maj_or": rng.uniform(0.0, 1.0),
        "shuffle": rng.uniform(0.0, 1.0),
    }


# ----------------------------------------------------------------------------
# Partial product generation: returns rows, each a dict column -> literal
# ----------------------------------------------------------------------------

def ppg_simple(g: Aig, a: Sequence[int], b: Sequence[int], n: int) -> List[Dict[int, int]]:
    rows = []
    for j in range(n):
        rows.append({i + j: g.AND(a[i], b[j]) for i in range(n)})
    return rows


def ppg_booth4(g: Aig, a: Sequence[int], b: Sequence[int], n: int) -> List[Dict[int, int]]:
    width = 2 * n
    bb = lambda k: b[k] if 0 <= k < n else FALSE  # noqa: E731
    groups = n // 2 + 1
    rows: List[Dict[int, int]] = []
    extra: Dict[int, List[int]] = {}
    for j in range(groups):
        hi, mid, lo = bb(2 * j + 1), bb(2 * j), bb(2 * j - 1)
        neg = hi
        one = g.XOR(mid, lo)
        two = g.OR(g.AND(hi, g.AND(mid ^ 1, lo ^ 1)), g.AND(hi ^ 1, g.AND(mid, lo)))
        row: Dict[int, int] = {}
        for i in range(n + 1):
            col = 2 * j + i
            if col >= width:
                break
            ai = a[i] if i < n else FALSE
            aim1 = a[i - 1] if i >= 1 else FALSE
            sel = g.OR(g.AND(one, ai), g.AND(two, aim1))
            row[col] = g.XOR(sel, neg)
        rows.append(row)
        extra.setdefault(2 * j, []).append(neg)
        if n + 1 + 2 * j < width:
            extra.setdefault(n + 1 + 2 * j, []).append(neg ^ 1)
    const = (-sum(1 << (n + 1 + 2 * j) for j in range(groups))) % (1 << width)
    for col in range(width):
        if (const >> col) & 1:
            extra.setdefault(col, []).append(TRUE)
    # Each correction bit forms its own sparse row (used as-is by the array PPA).
    for col in sorted(extra):
        for lit in extra[col]:
            if lit != FALSE:
                rows.append({col: lit})
    return rows


# ----------------------------------------------------------------------------
# Partial product accumulation: rows/columns -> two rows (x, y)
# ----------------------------------------------------------------------------

def _rows_to_cols(rows: List[Dict[int, int]], width: int) -> List[List[int]]:
    cols: List[List[int]] = [[] for _ in range(width)]
    for row in rows:
        for col, lit in row.items():
            if col < width and lit != FALSE:
                cols[col].append(lit)
    return cols


def _maybe_shuffle(g: Aig, bits: List[int]) -> None:
    if len(bits) > 1 and g.rng.random() < g.style["shuffle"]:
        g.rng.shuffle(bits)


def _two_rows(cols: List[List[int]]) -> Tuple[List[int], List[int]]:
    xs, ys = [], []
    for bits in cols:
        assert len(bits) <= 2, "reduction did not finish"
        xs.append(bits[0] if len(bits) > 0 else FALSE)
        ys.append(bits[1] if len(bits) > 1 else FALSE)
    return xs, ys


def ppa_array(g: Aig, rows: List[Dict[int, int]], width: int) -> Tuple[List[int], List[int]]:
    """Carry-save array: add one partial-product row at a time."""
    s: Dict[int, int] = dict(rows[0])
    c: Dict[int, int] = {}
    for row in rows[1:]:
        ns: Dict[int, int] = {}
        nc: Dict[int, int] = {}
        for col in range(width):
            ins = [v for v in (s.get(col), c.get(col), row.get(col)) if v is not None and v != FALSE]
            if not ins:
                continue
            if len(ins) == 1:
                ns[col] = ins[0]
                continue
            if len(ins) == 2:
                sm, co = g.HA(ins[0], ins[1])
            else:
                sm, co = g.FA(ins[0], ins[1], ins[2])
            ns[col] = sm
            if col + 1 < width:
                nc[col + 1] = co
        s, c = ns, nc
    xs = [s.get(col, FALSE) for col in range(width)]
    ys = [c.get(col, FALSE) for col in range(width)]
    return xs, ys


def ppa_wallace(g: Aig, cols: List[List[int]]) -> Tuple[List[int], List[int]]:
    width = len(cols)
    while max(len(b) for b in cols) > 2:
        new: List[List[int]] = [[] for _ in range(width)]
        for col, bits in enumerate(cols):
            bits = list(bits)
            _maybe_shuffle(g, bits)
            i = 0
            while len(bits) - i >= 3:
                sm, co = g.FA(bits[i], bits[i + 1], bits[i + 2])
                new[col].append(sm)
                if col + 1 < width:
                    new[col + 1].append(co)
                i += 3
            if len(bits) - i == 2 and len(bits) > 2:
                sm, co = g.HA(bits[i], bits[i + 1])
                new[col].append(sm)
                if col + 1 < width:
                    new[col + 1].append(co)
                i += 2
            new[col].extend(bits[i:])
        cols = new
    return _two_rows(cols)


def ppa_dadda(g: Aig, cols: List[List[int]]) -> Tuple[List[int], List[int]]:
    width = len(cols)
    hmax = max(len(b) for b in cols)
    seq = [2]
    while seq[-1] < hmax:
        seq.append(int(seq[-1] * 1.5))
    targets = [d for d in reversed(seq) if d < hmax]
    for target in targets:
        new: List[List[int]] = [[] for _ in range(width)]
        incoming: List[List[int]] = [[] for _ in range(width + 1)]
        for col in range(width):
            bits = list(cols[col])
            _maybe_shuffle(g, bits)
            h = len(bits) + len(incoming[col])
            out: List[int] = list(incoming[col])
            while h > target:
                if h - target >= 2 and len(bits) >= 3:
                    sm, co = g.FA(bits.pop(), bits.pop(), bits.pop())
                    h -= 2
                elif len(bits) >= 2:
                    sm, co = g.HA(bits.pop(), bits.pop())
                    h -= 1
                else:
                    break
                out.append(sm)
                incoming[col + 1].append(co)
            out.extend(bits)
            new[col] = out
        cols = new
    return _two_rows(cols)


def ppa_compressor42(g: Aig, cols: List[List[int]]) -> Tuple[List[int], List[int]]:
    width = len(cols)
    while max(len(b) for b in cols) > 2:
        new: List[List[int]] = [[] for _ in range(width)]
        horizontal: List[int] = []
        for col in range(width):
            bits = list(cols[col])
            _maybe_shuffle(g, bits)
            next_horizontal: List[int] = []
            hin = list(horizontal)
            while len(bits) >= 4:
                x1, x2, x3, x4 = bits.pop(), bits.pop(), bits.pop(), bits.pop()
                cin = hin.pop() if hin else FALSE
                s1, cout = g.FA(x1, x2, x3)
                sm, carry = g.FA(s1, x4, cin)
                new[col].append(sm)
                if col + 1 < width:
                    next_horizontal.append(cout)
                    new[col + 1].append(carry)
            rest = bits + hin
            if len(rest) >= 3 and len(rest) + len(new[col]) > 2:
                sm, co = g.FA(rest.pop(), rest.pop(), rest.pop())
                new[col].append(sm)
                if col + 1 < width:
                    new[col + 1].append(co)
            new[col].extend(rest)
            horizontal = next_horizontal
        cols = new
    return _two_rows(cols)


def ppa_counter_wallace(g: Aig, cols: List[List[int]]) -> Tuple[List[int], List[int]]:
    width = len(cols)
    while max(len(b) for b in cols) > 2:
        new: List[List[int]] = [[] for _ in range(width)]
        for col in range(width):
            bits = list(cols[col])
            _maybe_shuffle(g, bits)
            while len(bits) >= 7:
                x = [bits.pop() for _ in range(7)]
                s1, c1 = g.FA(x[0], x[1], x[2])
                s2, c2 = g.FA(x[3], x[4], x[5])
                s3, c3 = g.FA(s1, s2, x[6])
                s4, c4 = g.FA(c1, c2, c3)
                new[col].append(s3)
                if col + 1 < width:
                    new[col + 1].append(s4)
                if col + 2 < width:
                    new[col + 2].append(c4)
            while len(bits) >= 3:
                sm, co = g.FA(bits.pop(), bits.pop(), bits.pop())
                new[col].append(sm)
                if col + 1 < width:
                    new[col + 1].append(co)
            new[col].extend(bits)
        cols = new
    return _two_rows(cols)


# ----------------------------------------------------------------------------
# Final stage adders: (x, y) -> sum bits (mod 2^width)
# ----------------------------------------------------------------------------

def _gp(g: Aig, xs: Sequence[int], ys: Sequence[int]) -> Tuple[List[int], List[int]]:
    gen = [g.AND(x, y) for x, y in zip(xs, ys)]
    prop = [g.XOR(x, y) for x, y in zip(xs, ys)]
    return gen, prop


def fsa_ripple(g: Aig, xs, ys) -> List[int]:
    out, c = [], FALSE
    for x, y in zip(xs, ys):
        s, c = g.FA(x, y, c, allow_xor_form=False)
        out.append(s)
    return out


def fsa_serial_prefix(g: Aig, xs, ys) -> List[int]:
    gen, prop = _gp(g, xs, ys)
    out, carry = [], FALSE
    for i in range(len(xs)):
        out.append(g.XOR(prop[i], carry))
        carry = g.OR(gen[i], g.AND(prop[i], carry))
    return out


def fsa_carry_skip(g: Aig, xs, ys, block: int = 4) -> List[int]:
    n = len(xs)
    _, prop = _gp(g, xs, ys)
    out, carry = [], FALSE
    for start in range(0, n, block):
        end = min(n, start + block)
        cin = carry
        c = cin
        for i in range(start, end):
            s = g.XOR(prop[i], c)
            c = g.MAJ(xs[i], ys[i], c, prop[i])
            out.append(s)
        skip = TRUE
        for i in range(start, end):
            skip = g.AND(skip, prop[i])
        carry = g.MUX(skip, cin, c)
    return out


def fsa_lookahead(g: Aig, xs, ys, block: int = 4) -> List[int]:
    n = len(xs)
    gen, prop = _gp(g, xs, ys)
    out, carry = [], FALSE
    for start in range(0, n, block):
        end = min(n, start + block)
        cin = carry
        carries = [cin]
        for i in range(start, end):
            # c_{i+1} = g_i | p_i g_{i-1} | ... | p_i..p_start cin
            terms = []
            for k in range(i, start - 1, -1):
                t = gen[k]
                for m in range(k + 1, i + 1):
                    t = g.AND(t, prop[m])
                terms.append(t)
            t = cin
            for m in range(start, i + 1):
                t = g.AND(t, prop[m])
            terms.append(t)
            acc = FALSE
            for t in terms:
                acc = g.OR(acc, t)
            carries.append(acc)
        for idx, i in enumerate(range(start, end)):
            out.append(g.XOR(prop[i], carries[idx]))
        carry = carries[-1]
    return out


def _prefix_pairs(kind: str, n: int) -> List[List[Tuple[int, int]]]:
    """Levels of (i, j) prefix operations: node i absorbs node j (j < i)."""
    levels: List[List[Tuple[int, int]]] = []
    if kind == "KS":
        d = 1
        while d < n:
            levels.append([(i, i - d) for i in range(d, n)])
            d *= 2
    elif kind == "SK":
        l = 0
        while (1 << l) < n:
            ops = []
            for i in range(n):
                if (i >> l) & 1:
                    j = ((i >> l) << l) - 1
                    ops.append((i, j))
            levels.append(ops)
            l += 1
    elif kind == "BK":
        d = 1
        while d < n:
            ops = [(i, i - d) for i in range(2 * d - 1, n, 2 * d)]
            if ops:
                levels.append(ops)
            d *= 2
        d //= 2
        while d >= 1:
            ops = [(i, i - d) for i in range(3 * d - 1, n, 2 * d)]
            if ops:
                levels.append(ops)
            d //= 2
    elif kind in ("LF", "HCA"):
        levels.append([(i, i - 1) for i in range(1, n, 2)])
        odd = list(range(1, n, 2))
        m = len(odd)
        if kind == "LF":
            l = 0
            while (1 << l) < m:
                ops = []
                for t in range(m):
                    if (t >> l) & 1:
                        u = ((t >> l) << l) - 1
                        ops.append((odd[t], odd[u]))
                levels.append(ops)
                l += 1
        else:
            d = 1
            while d < m:
                levels.append([(odd[t], odd[t - d]) for t in range(d, m)])
                d *= 2
        levels.append([(i, i - 1) for i in range(2, n, 2)])
    else:
        raise ValueError(kind)
    return levels


def fsa_prefix(g: Aig, xs, ys, kind: str) -> List[int]:
    n = len(xs)
    gen, prop = _gp(g, xs, ys)
    G, P = list(gen), list(prop)
    for ops in _prefix_pairs(kind, n):
        nG, nP = list(G), list(P)
        for i, j in ops:
            nG[i] = g.OR(G[i], g.AND(P[i], G[j]))
            nP[i] = g.AND(P[i], P[j])
        G, P = nG, nP
    out = [prop[0]]
    for i in range(1, n):
        out.append(g.XOR(prop[i], G[i - 1]))
    return out


# ----------------------------------------------------------------------------

def build(width: int, ppg: str, ppa: str, fsa: str, style_seed: int) -> Aig:
    rng = random.Random(style_seed)
    style = random_style(rng)
    g = Aig(2 * width, rng, style)
    a = [g.pi(i) for i in range(width)]
    b = [g.pi(width + i) for i in range(width)]
    W = 2 * width
    rows = ppg_simple(g, a, b, width) if ppg == "SP" else ppg_booth4(g, a, b, width)
    if ppa == "AR":
        xs, ys = ppa_array(g, rows, W)
    else:
        cols = _rows_to_cols(rows, W)
        fn = {"WT": ppa_wallace, "DT": ppa_dadda, "4to2": ppa_compressor42, "CWT": ppa_counter_wallace}[ppa]
        xs, ys = fn(g, cols)
    if fsa == "RC":
        outs = fsa_ripple(g, xs, ys)
    elif fsa == "SE":
        outs = fsa_serial_prefix(g, xs, ys)
    elif fsa == "CK":
        outs = fsa_carry_skip(g, xs, ys)
    elif fsa == "CL":
        outs = fsa_lookahead(g, xs, ys)
    else:
        outs = fsa_prefix(g, xs, ys, fsa)
    g.outputs = outs[:W]
    return g


# ----------------------------------------------------------------------------
# Simulation / AIGER I/O
# ----------------------------------------------------------------------------

def simulate(n_pi: int, ands: Sequence[Tuple[int, int]], outputs: Sequence[int], pi_values: Sequence[int], mask: int) -> List[int]:
    vals = [0] * (1 + n_pi + len(ands))
    for i, v in enumerate(pi_values):
        vals[1 + i] = v
    base = 1 + n_pi
    for k, (l0, l1) in enumerate(ands):
        v0 = vals[l0 >> 1] ^ (mask if l0 & 1 else 0)
        v1 = vals[l1 >> 1] ^ (mask if l1 & 1 else 0)
        vals[base + k] = v0 & v1
    return [vals[o >> 1] ^ (mask if o & 1 else 0) for o in outputs]


def check_multiplier(width: int, n_pi: int, ands, outputs, lanes: int = 256, seed: int = 12345) -> bool:
    rng = random.Random(seed)
    mask = (1 << lanes) - 1
    avals = [rng.getrandbits(width) for _ in range(lanes)]
    bvals = [rng.getrandbits(width) for _ in range(lanes)]
    # include corner cases
    avals[0], bvals[0] = (1 << width) - 1, (1 << width) - 1
    avals[1], bvals[1] = 0, (1 << width) - 1
    pis = []
    for i in range(width):
        pis.append(sum(((avals[k] >> i) & 1) << k for k in range(lanes)))
    for i in range(width):
        pis.append(sum(((bvals[k] >> i) & 1) << k for k in range(lanes)))
    outs = simulate(n_pi, ands, outputs, pis, mask)
    for k in range(lanes):
        prod = avals[k] * bvals[k]
        got = sum(((outs[i] >> k) & 1) << i for i in range(len(outputs)))
        if got != prod:
            return False
    return True


def write_aag(path: str, n_pi: int, ands: Sequence[Tuple[int, int]], outputs: Sequence[int]) -> None:
    M = n_pi + len(ands)
    lines = [f"aag {M} {n_pi} 0 {len(outputs)} {len(ands)}"]
    lines += [str(2 * (i + 1)) for i in range(n_pi)]
    lines += [str(o) for o in outputs]
    base = n_pi + 1
    for k, (l0, l1) in enumerate(ands):
        lhs = 2 * (base + k)
        hi, lo = max(l0, l1), min(l0, l1)
        lines.append(f"{lhs} {hi} {lo}")
    with open(path, "w") as f:
        f.write("\n".join(lines) + "\n")
