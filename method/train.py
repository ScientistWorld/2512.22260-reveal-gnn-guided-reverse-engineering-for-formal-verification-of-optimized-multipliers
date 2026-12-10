"""Train ReVEAL (or an ablation / the full-graph baseline) and predict.

Pipeline per run:
  1. featurize train/dev/test netlists (cached under --cache-dir)
  2. train one model per optimization operator (paper: "200 epochs per
     optimization operator") with the multi-task hierarchical loss
     L = L_ppa + L_topo + alpha * L_sub, alpha calibrated from gradient
     norms over the first 100 iterations (Eq. 9)
  3. write results/<name>/predictions.jsonl for every dev and test case:
     {"case_id", "ppg", "ppa", "fsa_top3"} and per-case probabilities.

Training is deterministic for a given seed (deterministic torch algorithms).
"""

from __future__ import annotations

import os

os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")

import argparse  # noqa: E402
import json  # noqa: E402
import math  # noqa: E402
import pickle  # noqa: E402
import random  # noqa: E402
import resource  # noqa: E402
import time  # noqa: E402
from pathlib import Path  # noqa: E402
from typing import Dict, List  # noqa: E402

import torch  # noqa: E402
import torch.nn.functional as F  # noqa: E402

from data.aig import FSA_LABELS, NON_TREE_FSA, OPTIMIZATIONS, PPA_LABELS, PPG_LABELS, TREE_FSA, iter_split  # noqa: E402
from method.features import featurize  # noqa: E402
from method.model import RevealNet  # noqa: E402


def set_determinism(seed: int) -> None:
    random.seed(seed)
    torch.manual_seed(seed)
    torch.use_deterministic_algorithms(True, warn_only=True)
    torch.backends.cudnn.benchmark = False
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


# ----------------------------------------------------------------------------
# features
# ----------------------------------------------------------------------------

def load_features(split: str, use_cones: bool, use_wf: bool, cache_dir: Path, bench_dir: Path | None) -> List[Dict]:
    tag = f"{'cones' if use_cones else 'full'}_{'word' if use_wf else 'basic'}_{split}.pkl"
    path = cache_dir / tag
    if path.exists():
        with path.open("rb") as f:
            return pickle.load(f)
    t0 = time.time()
    feats = []
    for rec in iter_split(split, bench_dir):  # streamed: only one decoded netlist in memory
        feats.append(featurize(rec, use_cones=use_cones, use_word_features=use_wf))
        if len(feats) % 100 == 0:
            rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
            print(json.dumps({"featurizing": tag, "cases": len(feats), "seconds": round(time.time() - t0, 1), "max_rss_mb": round(rss)}), flush=True)
    cache_dir.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with tmp.open("wb") as f:
        pickle.dump(feats, f, protocol=pickle.HIGHEST_PROTOCOL)
    tmp.replace(path)
    print(json.dumps({"featurized": tag, "cases": len(feats), "seconds": round(time.time() - t0, 1)}), flush=True)
    return feats


def _graph_tensors(g: Dict, device: torch.device) -> Dict:
    n, dim = g["n"], g["dim"]
    x = torch.frombuffer(bytearray(g["x"]), dtype=torch.uint8).view(n, dim).float()
    src = torch.tensor(list(g["src"]), dtype=torch.long)
    dst = torch.tensor(list(g["dst"]), dtype=torch.long)
    in_deg = torch.bincount(dst, minlength=n).float().clamp_min(1.0)
    out_deg = torch.bincount(src, minlength=n).float().clamp_min(1.0)
    return {
        "n": n,
        "x": x.to(device),
        "src": src.to(device),
        "dst": dst.to(device),
        "inv_in": (1.0 / in_deg).unsqueeze(1).to(device),
        "inv_out": (1.0 / out_deg).unsqueeze(1).to(device),
    }


def tensorize(feats: List[Dict], device: torch.device) -> List[Dict]:
    out = []
    for f in feats:
        s = {
            "case_id": f["case_id"],
            "optimize": f["optimize"],
            "width": f["width"],
            "ppg_analysis": f["ppg_analysis"],
            "shared": f["shared_graph"],
            "ppa_g": _graph_tensors(f["ppa_graph"], device),
            "ppa_stats": torch.tensor(f["ppa_graph"]["stats"], dtype=torch.float32),
            "f_level": torch.tensor([f["f_level"]], dtype=torch.float32),
            "f_fan": torch.tensor(f["fsa_graph"]["f_fan"], dtype=torch.float32),
            "f_graph": torch.tensor(f["fsa_graph"]["f_graph"], dtype=torch.float32),
        }
        s["fsa_g"] = s["ppa_g"] if f["shared_graph"] else _graph_tensors(f["fsa_graph"], device)
        if "ppa" in f:
            is_tree = f["fsa"] in TREE_FSA
            s["y"] = {
                "ppg": PPG_LABELS.index(f["ppg"]),
                "ppa": PPA_LABELS.index(f["ppa"]),
                "topo": 1 if is_tree else 0,
                "sub": TREE_FSA.index(f["fsa"]) if is_tree else NON_TREE_FSA.index(f["fsa"]),
            }
        out.append(s)
    return out


def make_batch(samples: List[Dict], device: torch.device) -> Dict:
    xs, srcs, dsts, gids, inv_in, inv_out, sizes = [], [], [], [], [], [], []
    ppa_index, fsa_index = [], []
    offset = 0
    gcount = 0
    for s in samples:
        graphs = [s["ppa_g"]] if s["shared"] else [s["ppa_g"], s["fsa_g"]]
        ids = []
        for g in graphs:
            xs.append(g["x"])
            srcs.append(g["src"] + offset)
            dsts.append(g["dst"] + offset)
            inv_in.append(g["inv_in"])
            inv_out.append(g["inv_out"])
            gids.append(torch.full((g["n"],), gcount, dtype=torch.long, device=device))
            sizes.append(g["n"])
            ids.append(gcount)
            offset += g["n"]
            gcount += 1
        ppa_index.append(ids[0])
        fsa_index.append(ids[-1])
    graph = {
        "x": torch.cat(xs),
        "src": torch.cat(srcs),
        "dst": torch.cat(dsts),
        "inv_in": torch.cat(inv_in),
        "inv_out": torch.cat(inv_out),
        "graph_id": torch.cat(gids),
        "num_graphs": gcount,
        "inv_graph_size": (1.0 / torch.tensor(sizes, dtype=torch.float32, device=device).clamp_min(1.0)).unsqueeze(1),
    }
    batch = {
        "graph": graph,
        "ppa_index": torch.tensor(ppa_index, dtype=torch.long, device=device),
        "fsa_index": torch.tensor(fsa_index, dtype=torch.long, device=device),
        "ppa_stats": torch.stack([s["ppa_stats"] for s in samples]).to(device),
        "f_level": torch.stack([s["f_level"] for s in samples]).to(device),
        "f_fan": torch.stack([s["f_fan"] for s in samples]).to(device),
        "f_graph": torch.stack([s["f_graph"] for s in samples]).to(device),
    }
    if "y" in samples[0]:
        batch["y"] = {k: torch.tensor([s["y"][k] for s in samples], dtype=torch.long, device=device) for k in samples[0]["y"]}
    return batch


# ----------------------------------------------------------------------------
# training
# ----------------------------------------------------------------------------

def _losses(out: Dict, y: Dict, learned_ppg: bool) -> Dict[str, torch.Tensor]:
    bsz = y["ppa"].numel()
    tree = y["topo"] == 1
    sub = out["topology"].new_zeros(())
    if bool(tree.any()):
        sub = sub + F.cross_entropy(out["tree"][tree], y["sub"][tree], reduction="sum")
    if bool((~tree).any()):
        sub = sub + F.cross_entropy(out["non_tree"][~tree], y["sub"][~tree], reduction="sum")
    losses = {
        "ppa": F.cross_entropy(out["ppa"], y["ppa"]),
        "topo": F.cross_entropy(out["topology"], y["topo"]),
        "sub": sub / bsz,
    }
    losses["ppg"] = F.cross_entropy(out["ppg"], y["ppg"]) if learned_ppg else out["ppg"].sum() * 0.0
    return losses


def _sq_grad_norm(loss: torch.Tensor, params: List[torch.nn.Parameter]) -> float:
    grads = torch.autograd.grad(loss, params, retain_graph=True, allow_unused=True)
    return float(sum((g.detach() ** 2).sum() for g in grads if g is not None))


def train_model(samples: List[Dict], args, seed: int, device: torch.device, node_dim: int, log) -> tuple[RevealNet, float]:
    set_determinism(seed)
    model = RevealNet(node_dim, args.hidden, len(PPA_LABELS), len(NON_TREE_FSA), len(TREE_FSA)).to(device)
    opt = torch.optim.Adam(model.parameters(), lr=args.lr, weight_decay=args.weight_decay)
    params = [p for p in model.parameters() if p.requires_grad]
    order = list(range(len(samples)))
    rng = random.Random(seed)
    alpha = args.alpha if args.alpha > 0 else None
    sum_topo = sum_sub = 0.0
    it = 0
    for epoch in range(args.epochs):
        model.train()
        rng.shuffle(order)
        totals = {"loss": 0.0, "n": 0}
        for b in range(0, len(order), args.batch_size):
            batch = make_batch([samples[i] for i in order[b : b + args.batch_size]], device)
            out = model(batch)
            L = _losses(out, batch["y"], args.learned_ppg)
            if alpha is None:
                sum_topo += _sq_grad_norm(L["topo"], params)
                sum_sub += _sq_grad_norm(L["sub"], params)
                a = 1.0
            else:
                a = alpha
            loss = L["ppa"] + L["ppg"] + L["topo"] + a * L["sub"]
            opt.zero_grad(set_to_none=True)
            loss.backward()
            opt.step()
            it += 1
            if alpha is None and it == args.calib_iters:
                alpha = math.sqrt(sum_topo / max(sum_sub, 1e-12))
                log({"alpha_calibrated": alpha, "iterations": it})
            totals["loss"] += float(loss.detach()) * len(batch["y"]["ppa"])
            totals["n"] += len(batch["y"]["ppa"])
        if (epoch + 1) % 10 == 0 or epoch == 0:
            log({"epoch": epoch + 1, "loss": totals["loss"] / max(1, totals["n"])})
    if alpha is None:
        alpha = math.sqrt(sum_topo / max(sum_sub, 1e-12))
    return model, alpha


@torch.no_grad()
def predict_probs(model: RevealNet, samples: List[Dict], device: torch.device, batch_size: int = 32) -> List[Dict]:
    model.eval()
    rows = []
    for b in range(0, len(samples), batch_size):
        chunk = samples[b : b + batch_size]
        out = model(make_batch(chunk, device))
        probs = {k: torch.softmax(v, dim=1).cpu().tolist() for k, v in out.items()}
        for i, s in enumerate(chunk):
            rows.append({
                "case_id": s["case_id"],
                "ppg_analysis": s["ppg_analysis"],
                "ppg": probs["ppg"][i],
                "ppa": probs["ppa"][i],
                "topology": probs["topology"][i],
                "non_tree": probs["non_tree"][i],
                "tree": probs["tree"][i],
            })
    return rows


def decide(p: Dict, use_ppg_analysis: bool) -> Dict:
    """Turn class probabilities into the submitted architecture prediction.

    Rank 1 follows the hierarchy (Eq. 6 then Eq. 7); ranks 2-3 are the next
    most likely adders under p(topology) * p(subtype | topology)."""
    argmax = lambda v: max(range(len(v)), key=lambda i: v[i])  # noqa: E731
    ppg = p["ppg_analysis"] if use_ppg_analysis else PPG_LABELS[argmax(p["ppg"])]
    ppa = PPA_LABELS[argmax(p["ppa"])]
    pt = p["topology"]
    if pt[1] > pt[0]:
        top1 = TREE_FSA[argmax(p["tree"])]
    else:
        top1 = NON_TREE_FSA[argmax(p["non_tree"])]
    score = {f: pt[0] * p["non_tree"][i] for i, f in enumerate(NON_TREE_FSA)}
    score.update({f: pt[1] * p["tree"][i] for i, f in enumerate(TREE_FSA)})
    rest = sorted((f for f in FSA_LABELS if f != top1), key=lambda f: (-score[f], FSA_LABELS.index(f)))
    return {"case_id": p["case_id"], "ppg": ppg, "ppa": ppa, "fsa_top3": [top1] + rest[:2]}


def write_outputs(out_dir: Path, prob_rows: List[Dict], use_ppg_analysis: bool) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    with (out_dir / "probs.jsonl").open("w") as f:
        for r in prob_rows:
            f.write(json.dumps(r) + "\n")
    with (out_dir / "predictions.jsonl").open("w") as f:
        for r in prob_rows:
            f.write(json.dumps(decide(r, use_ppg_analysis)) + "\n")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", default="reveal")
    ap.add_argument("--results-dir", default="results")
    ap.add_argument("--cache-dir", default="checkpoints/features")
    ap.add_argument("--bench-dir", default=None)
    ap.add_argument("--epochs", type=int, default=200)
    ap.add_argument("--lr", type=float, default=1e-3)
    ap.add_argument("--weight-decay", type=float, default=1e-4)
    ap.add_argument("--batch-size", type=int, default=32)
    ap.add_argument("--hidden", type=int, default=64)
    ap.add_argument("--alpha", type=float, default=0.0, help="<=0: calibrate (Eq. 9)")
    ap.add_argument("--calib-iters", type=int, default=100)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--no-cones", action="store_true", help="ablation: whole netlist instead of critical cones")
    ap.add_argument("--no-word-features", action="store_true", help="ablation: basic AIG node features only")
    ap.add_argument("--learned-ppg", action="store_true", help="predict PPG with a learned head instead of cone analysis")
    ap.add_argument("--joint-optimizations", action="store_true", help="one model for all optimization operators")
    ap.add_argument("--predict-only", action="store_true", help="reuse saved model_<group>.pt files in the run directory; no training")
    args = ap.parse_args()

    use_cones = not args.no_cones
    use_wf = not args.no_word_features
    cache = Path(args.cache_dir)
    bench = Path(args.bench_dir) if args.bench_dir else None
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    out_dir = Path(args.results_dir) / args.name
    out_dir.mkdir(parents=True, exist_ok=True)
    log_f = (out_dir / ("predict_log.jsonl" if args.predict_only else "train_log.jsonl")).open("w")

    def log(obj):
        line = json.dumps(obj)
        print(line, flush=True)
        log_f.write(line + "\n")
        log_f.flush()

    t0 = time.time()
    train = [] if args.predict_only else tensorize(load_features("train", use_cones, use_wf, cache, bench), device)
    evals = tensorize(load_features("dev", use_cones, use_wf, cache, bench) + load_features("test", use_cones, use_wf, cache, bench), device)
    node_dim = evals[0]["ppa_g"]["x"].shape[1]
    log({"run": args.name, "device": str(device), "train": len(train), "eval": len(evals), "node_dim": node_dim, "load_s": round(time.time() - t0, 1)})

    groups = [None] if args.joint_optimizations else OPTIMIZATIONS
    prob_rows: Dict[str, Dict] = {}
    alphas = {}
    for grp in groups:
        tr = [s for s in train if grp is None or s["optimize"] == grp]
        ev = [s for s in evals if grp is None or s["optimize"] == grp]
        t1 = time.time()
        if args.predict_only:
            model = RevealNet(node_dim, args.hidden, len(PPA_LABELS), len(NON_TREE_FSA), len(TREE_FSA)).to(device)
            model.load_state_dict(torch.load(out_dir / f"model_{grp or 'all'}.pt", map_location=device))
            for r in predict_probs(model, ev, device):
                prob_rows[r["case_id"]] = r
            log({"group": grp, "predicted": len(ev), "model": f"model_{grp or 'all'}.pt"})
            continue
        model, alpha = train_model(tr, args, args.seed, device, node_dim, lambda o, g=grp: log({"group": g, **o}))
        alphas[str(grp)] = alpha
        torch.save(model.state_dict(), out_dir / f"model_{grp or 'all'}.pt")
        train_pred = [decide(r, not args.learned_ppg) for r in predict_probs(model, tr, device)]
        acc = sum(
            1 for s, r in zip(tr, train_pred)
            if r["ppa"] == PPA_LABELS[s["y"]["ppa"]]
            and r["fsa_top3"][0] == (TREE_FSA if s["y"]["topo"] else NON_TREE_FSA)[s["y"]["sub"]]
        ) / max(1, len(tr))
        log({"group": grp, "train_ppa_fsa_top1": acc, "alpha": alpha, "train_s": round(time.time() - t1, 1)})
        for r in predict_probs(model, ev, device):
            prob_rows[r["case_id"]] = r
    rows = [prob_rows[s["case_id"]] for s in evals]
    write_outputs(out_dir, rows, use_ppg_analysis=not args.learned_ppg)
    cfg_path = out_dir / "run_config.json"
    if args.predict_only:
        config = json.loads(cfg_path.read_text()) if cfg_path.exists() else vars(args)
        config["repredicted_with_saved_models"] = True
    else:
        config = vars(args) | {"alpha": alphas, "device": str(device), "total_s": round(time.time() - t0, 1)}
    cfg_path.write_text(json.dumps(config, indent=2))
    log({"wrote": str(out_dir / "predictions.jsonl"), "cases": len(rows)})


if __name__ == "__main__":
    main()
