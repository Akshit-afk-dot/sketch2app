"""Layout-stage tests: metrics, noise model, LAN server contract."""

import json
from pathlib import Path
from typing import Any

import numpy as np

from s2a.layout.metrics import mean_scores, parse_output, score, tree_similarity
from s2a.layout.noise import corrupt
from s2a.layout.server import create_app, echo_backend
from s2a.paths import SPEC_DIR
from s2a.spec import canonical_json


def _spec(stem: str) -> dict[str, Any]:
    return json.loads((SPEC_DIR / "examples" / f"{stem}.json").read_text(encoding="utf-8"))  # type: ignore[no-any-return]


def test_perfect_prediction_scores_one() -> None:
    gold = _spec("10_login_list_nav")
    s = score(canonical_json(gold), gold)
    assert s == {
        "json_valid": 1.0, "schema_valid": 1.0, "tree_similarity": 1.0, "type_f1": 1.0, "link_f1": 1.0,
        "label_accuracy": 1.0, "screens_correct": 1.0,
    }  # fmt: skip


def test_invalid_outputs_score_zero_and_link_metric_only_when_defined() -> None:
    gold = _spec("01_login")
    assert score("not json", gold)["json_valid"] == 0.0
    s = score('{"v": 2}', gold)
    assert s["json_valid"] == 1.0 and s["schema_valid"] == 0.0 and s["tree_similarity"] == 0.0
    assert s["link_f1"] is None, "gold has no links: metric undefined, not a free 1.0"
    m = mean_scores([score(canonical_json(gold), gold), s])
    assert m["schema_valid"] == 0.5 and "link_f1" in m


def test_tree_similarity_degrades_with_structural_errors() -> None:
    gold = _spec("01_login")
    pred = json.loads(canonical_json(gold))
    pred["screens"][0]["body"]["c"].pop()  # one element missing
    sim = tree_similarity(pred, gold)
    assert 0.8 < sim < 1.0


def test_parse_output_tolerates_prose() -> None:
    assert parse_output('Sure! {"a": 1} hope that helps') == {"a": 1}
    assert parse_output("no braces") is None


def test_noise_model_applies_measured_rates() -> None:
    el = {
        "v": 1,
        "frames": [{"id": 0, "box": [0, 0, 360, 720]}],
        "elements": [
            {"id": i, "type": "btn", "box": [10, 10 + 60 * i, 300, 40], "frame": 0, "text": "Sign in"}
            for i in range(200)
        ],
        "arrows": [],
    }
    stats = {
        "miss_rate": {"btn": 0.25},
        "confusion": {"btn": {"btn": 0.5, "card": 0.5}},
        "false_positives_per_sketch": 3.0,
        "false_positive_types": {"text": 1.0},
        "box_offset_std": 0.01,
        "cer": 0.0,
        "missing_text": 0.0,
    }
    out = corrupt(el, stats, np.random.default_rng(0))
    btn_like = [e for e in out["elements"] if e["id"] < 10_000]
    assert 120 < len(btn_like) < 180, "about 25% missed"
    types = {e["type"] for e in btn_like}
    assert types == {"btn", "card"}
    clean = corrupt(el, stats, np.random.default_rng(0), strength=0.0)
    assert clean["elements"] == el["elements"]


def test_server_generate_contract() -> None:
    client = create_app(echo_backend(), "echo", "none").test_client()
    assert client.get("/health").get_json() == {"backend": "echo", "model": "none"}
    r = client.post("/generate", json={"prompt": "Convert...\nS1\n1 btn 1,2,3,4", "temperature": 0.3})
    assert r.status_code == 200 and r.get_json()["output"] == "1 btn 1,2,3,4"
    assert client.post("/generate", json={"temperature": 0}).status_code == 400


def test_arrow_ends_survive_a_shaft_cut_into_pieces() -> None:
    """A photographed arrow: shaft split where it crosses other lines, barbs as separate strokes. Tail and
    head must come out the same whatever the stroke order."""
    from s2a.recognizer.decode import _arrow_ends

    shaft = [[[0, 0, 0], [40, 2, 0]], [[40, 2, 0], [80, 3, 0]], [[80, 3, 0], [120, 0, 0]]]
    barbs = [[[120, 0, 0], [108, -8, 0]], [[120, 0, 0], [108, 8, 0]]]
    for strokes in (shaft + barbs, barbs + shaft[::-1]):
        tail, head = _arrow_ends(strokes)
        assert tail == [0.0, 0.0] and head == [120.0, 0.0]


def test_import_run_finds_each_predictions_file(tmp_path: Path) -> None:
    from s2a.layout.import_run import find_predictions

    run = tmp_path / "sketch2app_llm_results_gemma-4-E4B"
    run.mkdir()
    for name in (
        "predictions_finetuned_gold.jsonl",
        "predictions_finetuned_recognizer.jsonl",
        "predictions_fewshot_gold.jsonl",
        "predictions_finetuned_real_recognizer.jsonl",
        "predictions_other.jsonl",  # not a layout condition: ignored
        "metrics.json",
    ):
        (run / name).write_text("", encoding="utf-8")
    found = [(kind, data, inp, p.name) for kind, data, inp, p in find_predictions(tmp_path)]
    assert found == [
        ("fewshot", "synth", "gold", "predictions_fewshot_gold.jsonl"),
        ("finetuned", "synth", "gold", "predictions_finetuned_gold.jsonl"),
        ("finetuned", "real", "recognizer", "predictions_finetuned_real_recognizer.jsonl"),
        ("finetuned", "synth", "recognizer", "predictions_finetuned_recognizer.jsonl"),
    ]


def test_paired_comparison_counts_and_bounds() -> None:
    from s2a.layout.compare import bootstrap_ci, paired

    diff = np.array([0.1, 0.1, -0.05, 0.0, 0.0, 0.2])
    p = paired(diff)
    assert (p["wins"], p["losses"], p["ties"]) == (3, 1, 2)
    assert abs(p["mean"] - diff.mean()) < 1e-12
    lo, hi = p["ci95"]
    assert lo <= p["mean"] <= hi
    assert bootstrap_ci(diff) == bootstrap_ci(diff)  # fixed seed: the same interval every time
    assert bootstrap_ci(np.zeros(5)) == (0.0, 0.0)  # no spread, no interval


def test_fallback_replaces_only_invalid_outputs() -> None:
    from s2a.layout.compare import with_fallback

    model = np.array([0.9, 0.0, 0.6, 0.0])
    valid = np.array([True, False, True, False])
    rules = np.array([0.8, 0.7, 0.9, 0.5])
    # the model's own score where it validates (even when the rules were better), the rules' score elsewhere
    assert with_fallback(model, valid, rules).tolist() == [0.9, 0.7, 0.6, 0.5]
