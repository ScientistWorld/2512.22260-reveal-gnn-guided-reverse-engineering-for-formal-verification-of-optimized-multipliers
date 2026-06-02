"""Train and run the scaled ReVEAL reproduction."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import random
from typing import Dict, List

import torch
import torch.nn.functional as F

from data.circuit_graph import FSA_LABELS, NON_TREE_FSA, PPA_LABELS, PPG_LABELS, TREE_FSA, TREE_FSA_LIST, generate_dataset, load_jsonl
from method.features import featurize_circuit
from method.model import RevealNet


def _parse_int_list(text: str) -> List[int]:
    return [int(x) for x in text.split(",") if x.strip()]


def _parse_str_list(text: str) -> List[str]:
    return [x.strip() for x in text.split(",") if x.strip()]


def _load_features(path: Path, use_cones: bool, use_word_features: bool) -> List[Dict]:
    return [featurize_circuit(item, use_cones=use_cones, use_word_features=use_word_features) for item in load_jsonl(path)]


def _tensorize_graph(graph: Dict, device: torch.device) -> None:
    graph["x_tensor"] = torch.tensor(graph["x"], dtype=torch.float32, device=device)
    if graph["edges"]:
        graph["edge_index_tensor"] = torch.tensor(graph["edges"], dtype=torch.long, device=device).t().contiguous()
    else:
        graph["edge_index_tensor"] = torch.empty((2, 0), dtype=torch.long, device=device)
    graph["graph_attr_tensor"] = torch.tensor(graph["graph_attr"], dtype=torch.float32, device=device)


def _tensorize_samples(samples: List[Dict], device: torch.device) -> None:
    for sample in samples:
        _tensorize_graph(sample["ppa_graph"], device)
        _tensorize_graph(sample["fsa_graph"], device)


def _labels(sample: Dict, device: torch.device) -> Dict[str, torch.Tensor]:
    is_tree = 1 if sample["fsa"] in TREE_FSA else 0
    return {
        "ppa": torch.tensor(PPA_LABELS.index(sample["ppa"]), dtype=torch.long, device=device),
        "topology": torch.tensor(is_tree, dtype=torch.long, device=device),
        "non_tree": torch.tensor(NON_TREE_FSA.index(sample["fsa"]) if not is_tree else 0, dtype=torch.long, device=device),
        "tree": torch.tensor(TREE_FSA_LIST.index(sample["fsa"]) if is_tree else 0, dtype=torch.long, device=device),
    }


def train_model(
    train: List[Dict],
    epochs: int,
    lr: float,
    alpha: float,
    ppa_weight: float,
    seed: int,
    device: torch.device,
    hidden: int,
) -> RevealNet:
    random.seed(seed)
    torch.manual_seed(seed)
    node_dim = len(train[0]["ppa_graph"]["x"][0])
    graph_dim = len(train[0]["ppa_graph"]["graph_attr"])
    model = RevealNet(node_dim, graph_dim, len(PPA_LABELS), len(NON_TREE_FSA), len(TREE_FSA_LIST), hidden=hidden).to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    for epoch in range(epochs):
        random.shuffle(train)
        total_loss = 0.0
        for sample in train:
            out = model.forward_sample(sample, device)
            lab = _labels(sample, device)
            loss = ppa_weight * F.cross_entropy(out["ppa"].unsqueeze(0), lab["ppa"].unsqueeze(0))
            loss = loss + 0.75 * ppa_weight * F.cross_entropy(out["ppa_attr"].unsqueeze(0), lab["ppa"].unsqueeze(0))
            loss = loss + F.cross_entropy(out["topology"].unsqueeze(0), lab["topology"].unsqueeze(0))
            if lab["topology"].item() == 1:
                loss = loss + alpha * F.cross_entropy(out["tree"].unsqueeze(0), lab["tree"].unsqueeze(0))
            else:
                loss = loss + alpha * F.cross_entropy(out["non_tree"].unsqueeze(0), lab["non_tree"].unsqueeze(0))
            opt.zero_grad()
            loss.backward()
            opt.step()
            total_loss += float(loss.detach().cpu())
        print(json.dumps({"epoch": epoch + 1, "loss": total_loss / max(1, len(train))}), flush=True)
    return model


@torch.no_grad()
def predict(model: RevealNet, samples: List[Dict], device: torch.device) -> List[Dict]:
    model.eval()
    rows = []
    for sample in samples:
        out = model.forward_sample(sample, device)
        ppa_scores = torch.softmax(out["ppa"] + 0.5 * out["ppa_attr"], dim=0)
        topo = int(torch.argmax(out["topology"]).item())
        head_scores = torch.softmax(out["tree" if topo == 1 else "non_tree"], dim=0)
        fsa_space = TREE_FSA_LIST if topo == 1 else NON_TREE_FSA
        fsa_rank = sorted(zip(fsa_space, head_scores.detach().cpu().tolist()), key=lambda x: x[1], reverse=True)
        # Include the other hierarchy with low score for top-k completeness.
        other_scores = torch.softmax(out["non_tree" if topo == 1 else "tree"], dim=0)
        other_space = NON_TREE_FSA if topo == 1 else TREE_FSA_LIST
        fsa_rank += sorted(zip(other_space, (0.01 * other_scores).detach().cpu().tolist()), key=lambda x: x[1], reverse=True)
        rows.append(
            {
                "arch": sample["arch"],
                "width": sample["width"],
                "optimize": sample["optimize"],
                "true_ppg": sample["true_ppg"],
                "pred_ppg": sample["ppg"],
                "true_ppa": sample["ppa"],
                "pred_ppa": PPA_LABELS[int(torch.argmax(ppa_scores).item())],
                "true_fsa": sample["fsa"],
                "pred_fsa_top3": [x for x, _ in fsa_rank[:3]],
                "pred_fsa": fsa_rank[0][0],
                "template_verified": sample["ppg"] == sample["true_ppg"] and PPA_LABELS[int(torch.argmax(ppa_scores).item())] == sample["ppa"] and sample["fsa"] in [x for x, _ in fsa_rank[:3]],
            }
        )
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="data/reveal_synth")
    ap.add_argument("--results-dir", default="results/reveal")
    ap.add_argument("--epochs", type=int, default=12)
    ap.add_argument("--lr", type=float, default=2e-3)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--no-cones", action="store_true")
    ap.add_argument("--no-word-features", action="store_true")
    ap.add_argument("--ppa-weight", type=float, default=3.0)
    ap.add_argument("--hidden", type=int, default=48)
    ap.add_argument("--train-widths", default="8,10,12,14")
    ap.add_argument("--test-widths", default="16,24")
    ap.add_argument("--optimizations", default="dc2,resyn3")
    ap.add_argument("--name", default="reveal")
    args = ap.parse_args()
    data_dir = Path(args.data_dir)
    if not (data_dir / "train.jsonl").exists():
        generate_dataset(
            data_dir,
            train_widths=_parse_int_list(args.train_widths),
            test_widths=_parse_int_list(args.test_widths),
            optimizations=_parse_str_list(args.optimizations),
        )
    use_cones = not args.no_cones
    use_word_features = not args.no_word_features
    train = _load_features(data_dir / "train.jsonl", use_cones, use_word_features)
    test = _load_features(data_dir / "test.jsonl", use_cones, use_word_features)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    _tensorize_samples(train, device)
    _tensorize_samples(test, device)
    model = train_model(train, args.epochs, args.lr, 3.2, args.ppa_weight, args.seed, device, args.hidden)
    out_dir = Path(args.results_dir) / args.name
    out_dir.mkdir(parents=True, exist_ok=True)
    torch.save(model.state_dict(), out_dir / "model.pt")
    preds = predict(model, test, device)
    with (out_dir / "predictions.jsonl").open("w") as f:
        for row in preds:
            f.write(json.dumps(row) + "\n")
    with (out_dir / "run_config.json").open("w") as f:
        json.dump(vars(args), f, indent=2)
    print(f"wrote {out_dir / 'predictions.jsonl'}")


if __name__ == "__main__":
    main()
