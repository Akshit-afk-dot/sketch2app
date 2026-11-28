"""Paired comparison of layout-model runs with the rule-based builder, on the samples the runs covered.

Why this exists. Mean tree similarity alone cannot say whether a gap of 0.01-0.02 is real, and it hides how
the app really uses a language model: its spec when that validates, the rule-based spec when it does not (the
policy in app/lib/layout/llm_layout.dart). So for each run, on exactly the samples the *first* run covered,
we report:

- the mean tree similarity of the raw outputs, and how many outputs are invalid (they score 0);
- the paired difference to the rule-based builder: mean, a 95% bootstrap interval (resampling the samples,
  fixed seed) and how many samples the model wins, loses and ties;
- the same for the app's policy as measured here, *without* its repair and retry steps (so it is
  conservative): the model's spec where it validates, the rule-based spec where it does not;
- for the first run, the paired difference to each other run on the same samples.

    python -m s2a.layout.compare --input gold
        --pred finetuned_gemma4_e4b=<predictions.jsonl>   # the first run defines the samples
        --pred finetuned_qwen=<predictions.jsonl>

Writes docs/results/layout_paired_<input>_<split>.json, which s2a.results renders.
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from typing import Any

import numpy as np

from s2a.data.collected import eval_root, eval_tag
from s2a.layout.evaluate import RESULTS, gold_specs, load_inputs, run_heuristic
from s2a.layout.metrics import score

SEED = 1234
RESAMPLES = 10_000
TIE = 1e-9


def bootstrap_ci(diff: np.ndarray, resamples: int = RESAMPLES, seed: int = SEED) -> tuple[float, float]:
    """95% percentile interval of the mean of [diff], resampling its entries with replacement."""
    rng = np.random.default_rng(seed)
    means = diff[rng.integers(0, len(diff), size=(resamples, len(diff)))].mean(axis=1)
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def paired(diff: np.ndarray) -> dict[str, Any]:
    """Mean paired difference with its interval, and how many samples are won, lost and tied."""
    lo, hi = bootstrap_ci(diff)
    return {
        "mean": float(diff.mean()),
        "ci95": [lo, hi],
        "wins": int((diff > TIE).sum()),
        "losses": int((diff < -TIE).sum()),
        "ties": int((np.abs(diff) <= TIE).sum()),
    }


def with_fallback(model: np.ndarray, valid: np.ndarray, rules: np.ndarray) -> np.ndarray:
    """The app's policy as measured here: the model's score where its output validates, else the rules'."""
    return np.where(valid, model, rules)


def read_predictions(path: Path) -> dict[str, str]:
    rows = (json.loads(line) for line in path.open(encoding="utf-8") if line.strip())
    return {r["id"]: r["output"] for r in rows}


def tree_scores(
    outputs: dict[str, str], golds: dict[str, Any], ids: list[str]
) -> tuple[np.ndarray, np.ndarray]:
    """(tree similarity, output validates) per sample, in [ids] order; an invalid output scores 0."""
    rows = [score(outputs.get(k), golds[k]) for k in ids]
    tree = np.array([float(r["tree_similarity"] or 0.0) for r in rows])
    valid = np.array([bool(r["schema_valid"]) for r in rows])
    return tree, valid


def compare(inp: str, data: str, split: str, preds: list[tuple[str, Path]]) -> dict[str, Any]:
    base = eval_root(data) / split
    outputs = {name: read_predictions(path) for name, path in preds}
    first = preds[0][0]
    ids = sorted(outputs[first])
    for name, outs in outputs.items():
        missing = [k for k in ids if k not in outs]
        if missing:
            raise SystemExit(f"{name} does not cover {len(missing)} of the {len(ids)} samples of {first}")
    keep = set(ids)
    rule_out, _ = run_heuristic({k: v for k, v in load_inputs(base, inp).items() if k in keep})
    golds = gold_specs(base)
    rules, _ = tree_scores(rule_out, golds, ids)
    by_name = {name: tree_scores(outs, golds, ids) for name, outs in outputs.items()}
    methods: dict[str, Any] = {}
    for name, (tree, valid) in by_name.items():
        fallback = with_fallback(tree, valid, rules)
        methods[name] = {
            "tree_similarity": float(tree.mean()),
            "invalid": int((~valid).sum()),
            "vs_rules": paired(tree - rules),
            "with_rules_fallback": {
                "tree_similarity": float(fallback.mean()),
                "vs_rules": paired(fallback - rules),
            },
        }
    methods[first]["vs_other"] = {
        name: paired(by_name[first][0] - tree) for name, (tree, _) in by_name.items() if name != first
    }
    return {
        "meta": {
            "input": inp,
            "data": data,
            "split": split,
            "samples": len(ids),
            "ids_from": first,
            "resamples": RESAMPLES,
            "seed": SEED,
            "date": time.strftime("%Y-%m-%d"),
        },
        "rules": {"tree_similarity": float(rules.mean())},
        "methods": methods,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", choices=["gold", "recognizer"], default="gold")
    ap.add_argument("--data", choices=["synth", "real"], default="synth")
    ap.add_argument("--split", choices=["val", "test"], default="test")
    ap.add_argument(
        "--pred", action="append", required=True, metavar="NAME=PATH",
        help="a method's predictions JSONL; the first one defines the samples compared",
    )  # fmt: skip
    args = ap.parse_args()
    preds = [(spec.partition("=")[0], Path(spec.partition("=")[2])) for spec in args.pred]
    result = compare(args.input, args.data, args.split, preds)
    RESULTS.mkdir(parents=True, exist_ok=True)
    path = RESULTS / f"layout_paired_{args.input}_{eval_tag(args.data, args.split)}.json"
    path.write_text(json.dumps(result, indent=1), encoding="utf-8")
    print(f"wrote {path}")
    for name, m in result["methods"].items():
        v, f = m["vs_rules"], m["with_rules_fallback"]["vs_rules"]
        print(
            f"{name}: tree_sim {m['tree_similarity']:.3f} ({m['invalid']} invalid), "
            f"vs rules {v['mean']:+.4f} "
            f"[{v['ci95'][0]:+.4f}, {v['ci95'][1]:+.4f}]; with rules fallback {f['mean']:+.4f} "
            f"[{f['ci95'][0]:+.4f}, {f['ci95'][1]:+.4f}]"
        )


if __name__ == "__main__":
    main()
