"""Import a layout-model run from the fine-tuning notebook (Kaggle / Colab) and score it like every other row.

    python -m s2a.layout.import_run <sketch2app_llm_results_gemma-4-E4B.zip> --name gemma4_e4b

Unpacks the zip into $S2A_DATA_ROOT/runs/layout/<name>/, scores every
predictions_{finetuned,fewshot}_<condition>.jsonl in it with the same code as
`s2a.layout.evaluate --method predictions` (only the samples the run covered), and regenerates
docs/results.md. The notebook's own scores (metrics.json) are a check, not the reported numbers: the laptop
scores every model on the same gold files.
"""

from __future__ import annotations

import argparse
import re
import zipfile
from pathlib import Path

from s2a.layout.evaluate import evaluate_layout
from s2a.paths import data_root

# Conditions come from the bundle's eval file names: eval_test_gold.jsonl -> "gold",
# eval_real_test_recognizer.jsonl -> "real_recognizer".
PRED = re.compile(r"^predictions_(finetuned|fewshot)_(real_)?(gold|recognizer)\.jsonl$")


def find_predictions(folder: Path) -> list[tuple[str, str, str, Path]]:
    """(kind, data, input, path) for each predictions file in an unpacked run, in a stable order."""
    out = []
    for p in sorted(folder.rglob("predictions_*.jsonl")):
        m = PRED.match(p.name)
        if m:
            out.append((m.group(1), "real" if m.group(2) else "synth", m.group(3), p))
    return out


def unpack(zip_path: Path, name: str) -> Path:
    dest = data_root() / "runs" / "layout" / name
    dest.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path) as z:
        for member in z.namelist():  # refuse paths that would escape the destination
            if member.startswith(("/", "\\")) or ".." in Path(member).parts:
                raise SystemExit(f"unsafe path in zip: {member}")
        z.extractall(dest)
    return dest


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("zip", type=Path, help="the results zip downloaded from Kaggle / Colab")
    ap.add_argument("--name", required=True, help="model tag in result names, e.g. gemma4_e4b")
    args = ap.parse_args()
    folder = unpack(args.zip, args.name)
    found = find_predictions(folder)
    if not found:
        raise SystemExit(f"no predictions_*.jsonl in {args.zip}")
    for kind, data, inp, path in found:
        out, summary = evaluate_layout("predictions", inp, data, "test", path, f"{kind}_{args.name}")
        print(
            f"{kind:9} {data:5} {inp:10} samples={summary['meta']['samples']:4} "
            f"tree_sim={summary['tree_similarity']:.3f} -> {out.name}"
        )
    from s2a import results

    results.main()


if __name__ == "__main__":
    main()
