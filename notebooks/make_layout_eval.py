"""Writes notebooks/layout_eval_e4b.ipynb: scores the trained Gemma 4 E4B adapter on Kaggle. Edit here, then run:

    python notebooks/make_layout_eval.py notebooks/layout_eval_e4b.ipynb

Why a separate notebook: training finished in the first run and only its test generation was wrong (batched
generation with left padding), so this one does the evaluation alone. It is built so a failure costs minutes:
everything checkable is checked before anything slow starts, every spec is saved as soon as it exists, the two
test sets advance together so a cut-off run still scores both, and it stops itself if the outputs are bad.
"""

import json
import sys
from pathlib import Path

OUT = Path(sys.argv[1])

INTRO = r"""# Sketch2App: score the trained Gemma 4 E4B adapter

Generates specs for the **same 300 test samples** as the other layout models (rule-based builder, Qwen3.5-0.8B),
from the adapter trained in the first run (checkpoint-500). No training happens here.

**Needs two inputs attached:** the Sketch2App bundle dataset, and a dataset holding `adapter_model.safetensors`.
**Needs two settings:** Accelerator **GPU T4 x2** (one is used), **Internet on**. The second cell checks all four
within seconds and tells you what is missing.

**Run it with Save Version > Save & Run All (Commit).** You can close the browser.

**Reading the log:** after the model loads (about 5-10 minutes) a line appears every 5 samples with the share of
valid JSON and the time per spec. Valid JSON should be around 80-95%. If it is under 50% after the first 20 outputs,
the notebook stops by itself so no more GPU time is spent.

**When it ends:** Output tab > download `sketch2app_llm_results_gemma-4-E4B.zip`. It is capped at 8.5 hours and
still produces the zip, scoring whatever finished."""

CONFIG = r"""import os, time
RUN_START = time.time()
os.environ["CUDA_VISIBLE_DEVICES"] = "0"                     # Kaggle's T4 x2 offers two GPUs; Unsloth uses one
os.environ["UNSLOTH_COMPILE_LOCATION"] = "/tmp/unsloth_cache"  # keeps the Output tab down to the results
MODEL = "unsloth/gemma-4-E4B-it"
TAG = "gemma-4-E4B"
MAX_LEN = 2048
LORA_R, LORA_ALPHA = 16, 32          # must match the training run
SEED = 1234
TEST_SAMPLES = 300                   # the same samples as the other models
MAX_NEW_TOKENS = 1024
TIME_BUDGET_H = 8.5                  # stop and package before any session limit
GATE_AFTER = 20                      # outputs generated before the quality check
GATE_MIN_VALID = 0.5                 # healthy is about 0.9 (first run, unpadded prompts: 0.92)
ADAPTER_SHA256 = "0b91269c32f83dcc675f07bb0802ed4bcd813cf1086b38f513d1997609d1fcf4"  # checkpoint-500
WORK = "/kaggle/working"
OUT_DIR = f"{WORK}/out_{TAG}"
RESULTS_ZIP = f"{WORK}/sketch2app_llm_results_{TAG}"  # .zip is added"""

PREFLIGHT = r"""# Everything that can be checked in seconds, before anything slow. No torch import here: pip runs after this cell.
import glob, hashlib, subprocess, urllib.request, zipfile

problems = []

try:
    gpus = subprocess.run(["nvidia-smi", "-L"], capture_output=True, text=True, timeout=60).stdout.strip()
except Exception:
    gpus = ""
if "GPU" in gpus:
    print("GPU OK:", gpus.splitlines()[0])
else:
    problems.append("NO GPU: Settings > Accelerator > GPU T4 x2 (Kaggle asks for phone verification once).")

try:
    urllib.request.urlopen("https://huggingface.co", timeout=30)
    print("Internet OK")
except Exception as e:
    problems.append(f"NO INTERNET ({e}): turn on Internet in the right-hand Session options.")

def find_bundle():
    # Kaggle unpacks uploaded zips, so accept the folder or the zip itself.
    for hit in glob.glob("/kaggle/input/**/data/eval_test_gold.jsonl", recursive=True):
        return os.path.dirname(os.path.dirname(hit))
    for z in glob.glob("/kaggle/input/**/sketch2app_llm_bundle.zip", recursive=True):
        zipfile.ZipFile(z).extractall("/tmp/s2a_bundle")
        return "/tmp/s2a_bundle"
    return None

BUNDLE_DIR = find_bundle()
if BUNDLE_DIR:
    print("Bundle OK:", BUNDLE_DIR)
else:
    problems.append("BUNDLE MISSING: Add Input > your dataset made from sketch2app_llm_bundle.zip.")

def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()

ADAPTER_FILE = None
candidates = glob.glob("/kaggle/input/**/adapter_model.safetensors", recursive=True)
for path in candidates:
    if sha256(path) == ADAPTER_SHA256:
        ADAPTER_FILE = path
        break
if ADAPTER_FILE:
    print("Adapter OK:", ADAPTER_FILE)
elif candidates:
    problems.append(f"WRONG ADAPTER: {candidates} are not checkpoint-500. Upload "
                    "D:/sketch2app-data/llm/checkpoint500_adapter/adapter/adapter_model.safetensors.")
else:
    problems.append("ADAPTER MISSING: Upload > D:/sketch2app-data/llm/checkpoint500_adapter/adapter/adapter_model.safetensors.")

if problems:
    raise RuntimeError("Fix these, then Save & Run All again:\n  - " + "\n  - ".join(problems))
print("PREFLIGHT OK")"""

# Exact versions from the first run's versions.json: this combination is known to load and train the model.
INSTALL = (
    '!pip install -q "unsloth==2026.10.3" "transformers==5.17.0" "trl==1.13.0" "peft==0.21.2" '
    '"bitsandbytes==0.50.2" "datasets==4.8.5" "jsonschema==4.26.0" "apted==1.0.3"'
)

DATA = r"""import importlib.metadata as md, json, shutil, sys
os.makedirs(OUT_DIR, exist_ok=True)
sys.path.insert(0, f"{BUNDLE_DIR}/ml")
from s2a.layout.metrics import score, mean_scores   # same metric code as docs/results.md; fails here, not hours later

def read_jsonl(p):
    return [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]

tests = {cond: read_jsonl(f"{BUNDLE_DIR}/data/eval_test_{cond}.jsonl")[:TEST_SAMPLES] for cond in ("gold", "recognizer")}
print({k: len(v) for k, v in tests.items()}, "test samples")
versions = {p: md.version(p) for p in ("unsloth", "transformers", "trl", "peft", "torch", "bitsandbytes", "datasets")}
json.dump(versions, open(f"{OUT_DIR}/versions.json", "w"), indent=1); print(versions)"""

LOAD = r"""import torch
from peft import set_peft_model_state_dict
from safetensors.torch import load_file
from unsloth import FastModel
from unsloth.chat_templates import get_chat_template

# The same calls as the training run, so the adapter's modules exist under the same names.
model, tokenizer = FastModel.from_pretrained(model_name=MODEL, max_seq_length=MAX_LEN, load_in_4bit=True,
                                             full_finetuning=False, dtype=None)
model = FastModel.get_peft_model(
    model,
    finetune_vision_layers=False, finetune_language_layers=True,
    finetune_attention_modules=True, finetune_mlp_modules=True,
    r=LORA_R, lora_alpha=LORA_ALPHA, lora_dropout=0, bias="none", random_state=SEED,
    use_gradient_checkpointing="unsloth",
)
tokenizer = get_chat_template(tokenizer, chat_template="gemma-4")
TOK = getattr(tokenizer, "tokenizer", tokenizer)

# Load the adapter and prove it took: a silent mismatch would score the untrained base model.
state = load_file(ADAPTER_FILE)
loaded = set_peft_model_state_dict(model, state)
if getattr(loaded, "unexpected_keys", None):
    raise RuntimeError(f"Adapter does not fit the model: {loaded.unexpected_keys[:3]}")
params = dict(model.named_parameters())
for key, value in state.items():
    name = key.replace(".lora_A.weight", ".lora_A.default.weight").replace(".lora_B.weight", ".lora_B.default.weight")
    if name not in params:
        raise RuntimeError(f"Adapter tensor has no matching model parameter: {key}")
    if not torch.allclose(params[name].detach().float().cpu(), value.float(), rtol=1e-2, atol=1e-3):
        raise RuntimeError(f"Adapter tensor was not loaded: {key}")
print(f"Adapter verified: all {len(state)} tensors are in the model")
FastModel.for_inference(model)
print(f"GPU memory in use: {torch.cuda.memory_allocated() / 2**30:.1f} GB; loaded after {(time.time() - RUN_START) / 60:.1f} min")"""

GENERATE = r"""def chat(prompt):
    text = tokenizer.apply_chat_template([{"role": "user", "content": prompt}], tokenize=False, add_generation_prompt=True)
    return text.removeprefix("<bos>")  # exactly as in training: this tokenizer adds no <bos>, so neither path has one

@torch.no_grad()
def generate_one(prompt):
    # One prompt at a time: no padding. Padded prompts came out valid 13% of the time in the first run, unpadded 89%.
    enc = TOK([chat(prompt)], return_tensors="pt", add_special_tokens=True).to("cuda")
    gen = model.generate(**enc, max_new_tokens=MAX_NEW_TOKENS, do_sample=False, use_cache=True)
    return TOK.decode(gen[0, enc["input_ids"].shape[1]:], skip_special_tokens=True)

first = TOK([chat(tests["gold"][0]["prompt"])], add_special_tokens=True)["input_ids"][0]
if first[0] == first[1]:
    raise RuntimeError(f"Prompt starts with a doubled token: {first[:4]}")
print("Prompt format OK:", repr(chat("x")), "| first tokens", first[:4])"""

RUN = r"""# Both test sets advance together, so a cut-off run still scores both on the same samples.
import traceback
scores = {cond: [] for cond in tests}
times = []
stop_reason = None
files = {cond: open(f"{OUT_DIR}/predictions_finetuned_{cond}.jsonl", "w", encoding="utf-8") for cond in tests}

def valid_share(rows):
    return sum(r["json_valid"] for r in rows) / max(1, len(rows))

def generate_safely(prompt):
    try:
        return generate_one(prompt)
    except torch.cuda.OutOfMemoryError:
        torch.cuda.empty_cache()
        try:
            return generate_one(prompt)
        except torch.cuda.OutOfMemoryError:
            print("out of memory twice on one prompt; it counts as a failed output")
            return ""

deadline = RUN_START + TIME_BUDGET_H * 3600
gate_checked = False
try:
    for i in range(TEST_SAMPLES):
        for cond, rows in tests.items():
            if time.time() > deadline:
                stop_reason = f"time budget of {TIME_BUDGET_H} h reached"
                break
            row = rows[i]
            t0 = time.time()
            output = generate_safely(row["prompt"])
            ms = (time.time() - t0) * 1000
            files[cond].write(json.dumps({"id": row["id"], "output": output, "ms": ms}) + "\n")
            files[cond].flush()  # saved now: nothing is lost if the session dies
            scores[cond].append(score(output, row["gold"]))
            times.append(ms / 1000)
        if stop_reason:
            break
        everything = [r for rows in scores.values() for r in rows]
        if not gate_checked and len(everything) >= GATE_AFTER:
            gate_checked = True
            share = valid_share(everything)
            print(f"QUALITY CHECK: {share:.0%} valid JSON after {len(everything)} outputs (needs at least {GATE_MIN_VALID:.0%})")
            if share < GATE_MIN_VALID:
                stop_reason = f"only {share:.0%} valid JSON after {len(everything)} outputs: generation is still broken"
                break
        if i < 3 or (i + 1) % 5 == 0:
            per_spec = sum(times) / len(times)
            left_h = (TEST_SAMPLES - i - 1) * len(tests) * per_spec / 3600
            print(f"[{i + 1:3d}/{TEST_SAMPLES}] gold valid {valid_share(scores['gold']):.0%} | recognizer valid "
                  f"{valid_share(scores['recognizer']):.0%} | {per_spec:.0f} s per spec | about {left_h:.1f} h left", flush=True)
except Exception as e:  # keep what is done: the cell below still scores it and writes the zip
    traceback.print_exc()
    stop_reason = f"error: {e!r}"
finally:
    for f in files.values():
        f.close()"""

FINISH = r"""# Scores and the results zip. Runs for a finished run and for one that stopped early alike.
metrics = {"model": MODEL, "adapter": "checkpoint-500", "gen_batch": 1, "stop_reason": stop_reason,
           "hours": (time.time() - RUN_START) / 3600}
for cond, rows in scores.items():
    metrics[f"finetuned_{cond}"] = {**mean_scores(rows), "samples": len(rows),
                                    "seconds_per_spec_mean": sum(times) / max(1, len(times))}
json.dump(metrics, open(f"{OUT_DIR}/metrics.json", "w"), indent=1)
print(shutil.make_archive(RESULTS_ZIP, "zip", OUT_DIR))
print(json.dumps(metrics, indent=1))
print("=" * 70)
if stop_reason and "valid JSON" in stop_reason:
    print("STOPPED EARLY:", stop_reason, "\nDo not rerun. Send the log and the zip back for a diagnosis.")
elif stop_reason:
    print("STOPPED:", stop_reason, "\nThe zip scores the samples that finished. Download it from the Output tab.")
else:
    print("FINISHED. Download sketch2app_llm_results_gemma-4-E4B.zip from the Output tab.")"""


def code(src):
    return {"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [],
            "source": src.splitlines(keepends=True)}


def md(src):
    return {"cell_type": "markdown", "metadata": {}, "source": src.splitlines(keepends=True)}


nb = {
    "nbformat": 4,
    "nbformat_minor": 5,
    "metadata": {
        "accelerator": "GPU",
        "kernelspec": {"display_name": "Python 3", "name": "python3"},
        "language_info": {"name": "python"},
    },
    "cells": [md(INTRO), code(CONFIG), code(PREFLIGHT), code(INSTALL), code(DATA), code(LOAD), code(GENERATE),
              code(RUN), code(FINISH)],
}
for i, c in enumerate(nb["cells"]):
    c["id"] = f"cell-{i}"
OUT.write_text(json.dumps(nb, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
print("wrote", OUT)
