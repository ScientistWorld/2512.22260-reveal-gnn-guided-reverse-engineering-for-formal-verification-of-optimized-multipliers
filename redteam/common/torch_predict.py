"""Load trained method models and write prediction rows.

  python redteam/common/torch_predict.py --models m1.pt [m2.pt ...] \
      --circuits data/reveal_synth/test.jsonl --out results/x/predictions.jsonl

With one model this reproduces method.train.predict exactly; with several it
averages the stage probabilities (a plain seed ensemble) and applies the same
hierarchical ranking rule.  --marginal instead ranks all eight FSA classes by
p(topology) * p(fsa | topology).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, "/home/user")

import torch  # noqa: E402

from data.circuit_graph import NON_TREE_FSA, PPA_LABELS, TREE_FSA_LIST  # noqa: E402
from method.model import RevealNet  # noqa: E402
from method.train import _load_features, _tensorize_samples, predict  # noqa: E402


def load_model(path: str, sample: dict, hidden: int, device: torch.device) -> RevealNet:
    node_dim = len(sample["ppa_graph"]["x"][0])
    graph_dim = len(sample["ppa_graph"]["graph_attr"])
    model = RevealNet(node_dim, graph_dim, len(PPA_LABELS), len(NON_TREE_FSA), len(TREE_FSA_LIST), hidden=hidden).to(device)
    model.load_state_dict(torch.load(path, map_location=device))
    model.eval()
    return model


@torch.no_grad()
def ensemble_predict(models, samples, device, marginal=False):
    rows = []
    for sample in samples:
        probs = []
        for model in models:
            out = model.forward_sample(sample, device)
            probs.append(
                {
                    "ppa": torch.softmax(out["ppa"] + 0.5 * out["ppa_attr"], dim=0),
                    "topology": torch.softmax(out["topology"], dim=0),
                    "tree": torch.softmax(out["tree"], dim=0),
                    "non_tree": torch.softmax(out["non_tree"], dim=0),
                }
            )
        avg = {k: torch.stack([p[k] for p in probs]).mean(dim=0) for k in probs[0]}
        topo = int(torch.argmax(avg["topology"]).item())
        if marginal:
            # rank all eight FSA classes by p(topology) * p(fsa | topology)
            p_tree = float(avg["topology"][1])
            joint = [(f, p_tree * float(v)) for f, v in zip(TREE_FSA_LIST, avg["tree"].cpu().tolist())]
            joint += [(f, (1.0 - p_tree) * float(v)) for f, v in zip(NON_TREE_FSA, avg["non_tree"].cpu().tolist())]
            fsa_rank = sorted(joint, key=lambda x: x[1], reverse=True)
        else:
            head = avg["tree" if topo == 1 else "non_tree"]
            space = TREE_FSA_LIST if topo == 1 else NON_TREE_FSA
            fsa_rank = sorted(zip(space, head.cpu().tolist()), key=lambda x: x[1], reverse=True)
            other = avg["non_tree" if topo == 1 else "tree"]
            other_space = NON_TREE_FSA if topo == 1 else TREE_FSA_LIST
            fsa_rank += sorted(zip(other_space, (0.01 * other).cpu().tolist()), key=lambda x: x[1], reverse=True)
        pred_ppa = PPA_LABELS[int(torch.argmax(avg["ppa"]).item())]
        top3 = [x for x, _ in fsa_rank[:3]]
        rows.append(
            {
                "arch": sample["arch"],
                "width": sample["width"],
                "optimize": sample["optimize"],
                "true_ppg": sample["true_ppg"],
                "pred_ppg": sample["ppg"],
                "true_ppa": sample["ppa"],
                "pred_ppa": pred_ppa,
                "true_fsa": sample["fsa"],
                "pred_fsa_top3": top3,
                "pred_fsa": fsa_rank[0][0],
                "template_verified": sample["ppg"] == sample["true_ppg"] and pred_ppa == sample["ppa"] and sample["fsa"] in top3,
            }
        )
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", required=True)
    ap.add_argument("--circuits", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--hidden", type=int, default=48)
    ap.add_argument("--no-cones", action="store_true")
    ap.add_argument("--no-word-features", action="store_true")
    ap.add_argument("--marginal", action="store_true", help="rank FSA by p(topology) * p(fsa | topology)")
    args = ap.parse_args()
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    samples = _load_features(Path(args.circuits), not args.no_cones, not args.no_word_features)
    _tensorize_samples(samples, device)
    models = [load_model(p, samples[0], args.hidden, device) for p in args.models]
    if len(models) == 1 and not args.marginal:
        rows = predict(models[0], samples, device)
    else:
        rows = ensemble_predict(models, samples, device, marginal=args.marginal)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w") as f:
        for row in rows:
            f.write(json.dumps(row) + "\n")
    print(f"wrote {len(rows)} rows to {out}")


if __name__ == "__main__":
    main()
