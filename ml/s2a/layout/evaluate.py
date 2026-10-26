"""Evaluate layout methods on eval sketches; writes docs/results/layout_<method>_<input>_<split>.json.

    python -m s2a.layout.evaluate --method heuristic --input gold --split test
    python -m s2a.layout.evaluate --method heuristic --input recognizer --data real   # real sketches
    python -m s2a.layout.evaluate --method predictions --pred preds.jsonl --input gold --split test

Inputs: `gold` = the gold element list with gold labels (layout stage in isolation, perfect recognition
and handwriting); `recognizer` = elements predicted by the trained recognizer with labels copied from
matched gold elements (recognition errors included, handwriting assumed correct).
Methods: `heuristic` = the app's Dart builder (tool/batch.dart layout); `predictions` = a JSONL of model
outputs {"id": ..., "output": "<raw text>"} produced by the LLM notebook or the LAN server.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any

from s2a.data.collected import eval_root, eval_tag
from s2a.layout.metrics import mean_scores, score
from s2a.paths import REPO_ROOT

RESULTS = REPO_ROOT / "docs" / "results"


def load_inputs(base: Path, kind: str) -> dict[str, dict[str, Any]]:
    """id -> elements.v1 input for the layout stage, from an eval/<split> directory."""
    if kind == "gold":
        out = {}
        for p in sorted((base / "gold").glob("*.json")):
            g = json.loads(p.read_text(encoding="utf-8"))
            out[p.stem] = g["elements"]
        return out
    path = base / "recognized.jsonl"
    if not path.exists():
        raise SystemExit(f"{path} missing: run python -m s2a.layout.recognized (same --data/--split)")
    return {r["id"]: r["elements"] for r in map(json.loads, path.open(encoding="utf-8"))}


def gold_specs(base: Path) -> dict[str, dict[str, Any]]:
    return {
        p.stem: json.loads(p.read_text(encoding="utf-8"))["spec"]
        for p in sorted((base / "gold").glob("*.json"))
    }


def run_heuristic(inputs: dict[str, dict[str, Any]]) -> tuple[dict[str, str], dict[str, float]]:
    with tempfile.TemporaryDirectory() as tmp:
        src, dst = Path(tmp) / "in", Path(tmp) / "out"
        src.mkdir()
        for k, el in inputs.items():
            (src / f"{k}.json").write_text(json.dumps(el), encoding="utf-8")
        subprocess.run(
            ["dart", "run", "tool/batch.dart", "layout", str(src), str(dst)],
            cwd=REPO_ROOT / "app",
            check=True,
            shell=True,
        )
        timings = json.loads((dst / "_timings.json").read_text(encoding="utf-8"))["files"]
        outs = {
            k: (dst / f"{k}.json").read_text(encoding="utf-8") for k in inputs if (dst / f"{k}.json").exists()
        }
    return outs, {k.removesuffix(".json"): v / 1000 for k, v in timings.items()}


def evaluate_layout(
    method: str,
    inp: str = "gold",
    data: str = "synth",
    split: str = "test",
    pred: Path | None = None,
    name: str | None = None,
    only_ids: Path | None = None,
) -> tuple[Path, dict[str, Any]]:
    """Scores one layout method on one eval set; writes and returns the results JSON (path, summary)."""
    base = eval_root(data) / split
    inputs = load_inputs(base, inp)
    if only_ids:  # e.g. the rule-based baseline on exactly the samples an LLM run covered
        keep = {r["id"] for r in map(json.loads, only_ids.open(encoding="utf-8"))}
        inputs = {k: v for k, v in inputs.items() if k in keep}
    golds = gold_specs(base)
    ms: dict[str, float] = {}
    if method == "heuristic":
        outputs, ms = run_heuristic(inputs)
    else:
        if pred is None:
            raise ValueError("method=predictions needs a predictions file")
        records = [json.loads(line) for line in pred.open(encoding="utf-8") if line.strip()]
        outputs = {r["id"]: r["output"] for r in records}
        ms = {r["id"]: r.get("ms", float("nan")) for r in records}
        # A model run may cover only the first N test samples (LLM generation is slow): score exactly
        # those, never count the rest as failures. meta.samples records N.
        inputs = {k: v for k, v in inputs.items() if k in outputs}
    rows = [score(outputs.get(k), golds[k]) for k in sorted(inputs)]
    summary: dict[str, Any] = mean_scores(rows)
    times = sorted(v for v in ms.values() if v == v)
    summary["meta"] = {
        "method": method,
        "name": name or method,
        "input": inp,
        "data": data,
        "split": split,
        "samples": len(rows),
        "ms_per_sample_median": times[len(times) // 2] if times else None,
        "date": time.strftime("%Y-%m-%d"),
    }
    RESULTS.mkdir(parents=True, exist_ok=True)
    path = RESULTS / f"layout_{name or method}_{inp}_{eval_tag(data, split)}.json"
    path.write_text(json.dumps(summary, indent=1), encoding="utf-8")
    return path, summary


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--method", choices=["heuristic", "predictions"], required=True)
    ap.add_argument("--input", choices=["gold", "recognizer"], default="gold")
    ap.add_argument("--data", choices=["synth", "real"], default="synth")
    ap.add_argument("--split", choices=["val", "test"], default="test")
    ap.add_argument("--pred", type=Path, help="JSONL of model outputs (method=predictions)")
    ap.add_argument("--name", help="result name (default: method)")
    ap.add_argument("--only-ids", type=Path, help="JSONL with an `id` per line: score only those samples")
    args = ap.parse_args()
    _, summary = evaluate_layout(
        args.method, args.input, args.data, args.split, args.pred, args.name, args.only_ids
    )
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
