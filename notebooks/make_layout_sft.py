"""Writes notebooks/layout_sft.ipynb (Gemma 4 E4B QLoRA run for Kaggle / Colab). Edit here, then run:

    python notebooks/make_layout_sft.py notebooks/layout_sft.ipynb
"""

import json
import sys
from pathlib import Path

OUT = Path(sys.argv[1])

MD_INTRO = r"""# Sketch2App: layout LLM fine-tuning (Gemma 4 E4B, QLoRA)

Fine-tunes **Gemma 4 E4B** to turn a sketch's element list into the canonical UI spec JSON, scores it on the
**same 300 test samples** as the rule-based builder and the Qwen3.5-0.8B run, and exports the LoRA adapter, a
GGUF for LAN mode (llama.cpp on the laptop) and a `.litertlm` for the phone.

**Time on a free T4:** not measured yet. Training is about 4-6 h for 4,000 examples x 2 epochs. Generation runs
one prompt at a time (see GEN_BATCH), so each validation check and the 300-sample test runs take longer than the
first run's estimate; the first validation check's time sets the total. Training saves a checkpoint every 100
steps; if the session ends, running the notebook again continues from the last checkpoint. The results zip is
written as soon as the test scores exist, before the optional baseline and exports.

## Recommended: Kaggle (runs in the background, up to 12 h per session)

The second cell checks for a GPU and stops with a message if there is none, before anything slow starts.

1. kaggle.com > Datasets > New Dataset: upload `sketch2app_llm_bundle.zip` from `D:/sketch2app-data/llm/`
   (Kaggle unpacks it; that is fine).
2. kaggle.com > Code > New Notebook > File > Import Notebook: this file.
3. Right-hand panel: **Add Input** > your dataset. **Settings**: Accelerator **GPU T4 x2** (one is used),
   **Internet on** (needs a verified phone number once).
4. **Save Version > Save & Run All (Commit)**. You can close the browser; the run continues on Kaggle.
5. When it finishes, open the version > **Output** and download `sketch2app_llm_results_gemma-4-E4B.zip`
   (small, the one that matters), and if you want them `out_gemma-4-E4B/gguf/` (about 5 GB, laptop LAN mode)
   and `out_gemma-4-E4B/litertlm/` (phone).

**If a Kaggle run stops before the end** (12 h limit): open its Output, click **New Dataset** to turn the output
into a dataset, add that dataset as an input to this notebook, and commit again: the notebook finds
`ckpt/trainer/checkpoint-*` there and resumes.

## Alternative: Colab

Runtime > Change runtime type > **T4 GPU**, then Runtime > Run all. Allow Google Drive when asked: checkpoints
and results go to `MyDrive/sketch2app_e4b/`, so after a disconnect, **Run all** again resumes training. Upload
the bundle when prompted (or put `sketch2app_llm_bundle.zip` in `MyDrive/sketch2app_e4b/` beforehand).
Free Colab has 12 GB of RAM, which may not be enough for the LiteRT-LM export; Kaggle has 30 GB.

## Back on the laptop

`python -m s2a.layout.import_run <downloaded zip>` scores every predictions file on the same samples as the
other layout models and regenerates `docs/results.md` (see the last cell)."""

CONFIG = r"""# ---- configuration -------------------------------------------------------------------------------
import os
os.environ.setdefault("CUDA_VISIBLE_DEVICES", "0")  # one GPU: Kaggle's "T4 x2" offers two, Unsloth uses one
MODEL = "unsloth/gemma-4-E4B-it"      # Gemma 4 E4B: 4B effective parameters, about 8B with per-layer embeddings
TAG = "gemma-4-E4B"                   # names the output folder and the results zip
LOAD_4BIT = True                      # QLoRA on a 16 GB T4/P100; False only on a 40 GB+ GPU
MAX_LEN = 2048
TRAIN_EXAMPLES = 4000                 # same as the Qwen3.5-0.8B run, so the two models are comparable
EPOCHS = 2
LR = 2e-4
LORA_R, LORA_ALPHA = 16, 32
BATCH, GRAD_ACCUM = 2, 8              # effective batch 16; halved automatically if the GPU runs out of memory
EVAL_EVERY = 100                      # steps between validation generations (early stopping + checkpoints)
EVAL_SAMPLES = 32                     # validation prompts generated per check
PATIENCE = 3                          # stop after this many checks without tree-similarity improvement
TEST_SAMPLES = 300                    # test prompts per condition: the same samples as the other models
GEN_BATCH = 1                         # one prompt at a time: batched generation with left padding made Gemma 4 E4B
                                      # emit invalid JSON for every padded prompt in the first run (13% valid vs 89%
                                      # unpadded; Qwen, batched the same way, was unaffected). Slower, but correct.
RUN_FEWSHOT = True                    # the "base model, 3-shot" baseline row (about 1 h more)
EXPORT_GGUF = True                    # LAN mode: q4_k_m GGUF for llama.cpp on the laptop (about 5 GB)
EXPORT_LITERTLM = True                # on-device: .litertlm for LiteRT-LM (needs about 30 GB of RAM: Kaggle)
SEED = 1234
# Evaluate-only run: skip training and score the adapter in an attached dataset whose folder is named
# 'adapter' (adapter_model.safetensors + adapter_config.json, e.g. checkpoint-500 from an earlier run).
# Scores come first: the few-shot baseline and the exports are switched off in this mode.
EVAL_ONLY = False
if EVAL_ONLY:
    RUN_FEWSHOT = EXPORT_GGUF = EXPORT_LITERTLM = False"""

PREFLIGHT = r"""import torch
print("torch", torch.__version__, "| CUDA build", torch.version.cuda)
if not torch.cuda.is_available():
    raise RuntimeError(
        "This session has NO GPU, so it would train on the CPU (days, not hours). Stop the session. Then, in "
        "the right-hand Session options or Settings > Accelerator, pick GPU T4 x2 (Kaggle: verify your phone "
        "number first), and start the session again.")
print("GPU:", torch.cuda.get_device_name(0), f"{torch.cuda.get_device_properties(0).total_memory / 2**30:.1f} GB")"""

INSTALL = '!pip install -q "unsloth==2026.10.3" "jsonschema==4.26.0" "apted==1.0.3"'

SETUP = r"""import glob, json, os, shutil, sys, time, zipfile, importlib.metadata as md

# Where things go. Kaggle saves /kaggle/working with the version; on Colab, Google Drive survives a disconnect.
ON_KAGGLE = os.path.isdir("/kaggle/working")
WORK = "/kaggle/working" if ON_KAGGLE else "/content"
if not ON_KAGGLE:
    try:
        from google.colab import drive
        drive.mount("/content/drive")
        WORK = "/content/drive/MyDrive/sketch2app_e4b"
    except Exception as e:  # not on Colab, or Drive refused: outputs stay on the local disk
        print("Google Drive not mounted:", e)
OUT_DIR = f"{WORK}/out_{TAG}"      # adapter, predictions, metrics, gguf, litertlm
CKPT_DIR = f"{WORK}/ckpt"          # trainer checkpoints + early-stopping state (for resuming)
MERGED_DIR = "/tmp/merged"         # ~16 GB 16-bit model: local disk only (Kaggle output and free Drive are too small)
os.makedirs(OUT_DIR, exist_ok=True); os.makedirs(CKPT_DIR, exist_ok=True)

# Kaggle resume: a previous version's output added as an input dataset.
if ON_KAGGLE and not glob.glob(f"{CKPT_DIR}/trainer/checkpoint-*"):
    for prev in glob.glob("/kaggle/input/**/ckpt", recursive=True):
        if glob.glob(f"{prev}/trainer/checkpoint-*"):
            shutil.copytree(prev, CKPT_DIR, dirs_exist_ok=True)
            print("resuming from", prev)
            break

# The bundle: Kaggle unpacks uploaded zips, so accept a folder or the zip itself.
def find_bundle():
    for d in glob.glob("/kaggle/input/**/data/sft_train.jsonl", recursive=True):
        return os.path.dirname(os.path.dirname(d))
    for z in [f"{WORK}/sketch2app_llm_bundle.zip", "/content/sketch2app_llm_bundle.zip"] + glob.glob(
            "/kaggle/input/**/sketch2app_llm_bundle.zip", recursive=True):
        if os.path.exists(z):
            zipfile.ZipFile(z).extractall("/tmp/s2a_bundle")
            return "/tmp/s2a_bundle"
    from google.colab import files
    files.upload()  # pick sketch2app_llm_bundle.zip
    zipfile.ZipFile("/content/sketch2app_llm_bundle.zip").extractall("/tmp/s2a_bundle")
    return "/tmp/s2a_bundle"

BUNDLE_DIR = find_bundle()
sys.path.insert(0, f"{BUNDLE_DIR}/ml")
from s2a.layout.metrics import score, mean_scores  # same metric code as docs/results.md

def read_jsonl(p):
    return [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]

D = f"{BUNDLE_DIR}/data"
train = read_jsonl(f"{D}/sft_train.jsonl")
val = read_jsonl(f"{D}/sft_val.jsonl")
# eval_test_{gold,recognizer}: synthetic test; eval_real_test_*: held-out Collect-mode sketches (if any)
tests = {os.path.basename(p)[5:-6].replace("test_", "", 1): read_jsonl(p)[:TEST_SAMPLES]
         for p in sorted(glob.glob(f"{D}/eval_*test_*.jsonl"))}
import random; random.Random(SEED).shuffle(train); train = train[:TRAIN_EXAMPLES]
print(len(train), "train,", len(val), "val,", {k: len(v) for k, v in tests.items()}, "test")
versions = {p: md.version(p) for p in ("unsloth", "transformers", "trl", "peft", "torch", "bitsandbytes", "datasets")}
json.dump(versions, open(f"{OUT_DIR}/versions.json", "w"), indent=1); print(versions)"""

LOAD = r"""import torch
from unsloth import FastModel
model, tokenizer = FastModel.from_pretrained(model_name=MODEL, max_seq_length=MAX_LEN, load_in_4bit=LOAD_4BIT,
                                             full_finetuning=False, dtype=None)
model = FastModel.get_peft_model(
    model,
    finetune_vision_layers=False, finetune_language_layers=True,   # text only
    finetune_attention_modules=True, finetune_mlp_modules=True,     # all linear layers
    r=LORA_R, lora_alpha=LORA_ALPHA, lora_dropout=0, bias="none", random_state=SEED,
    use_gradient_checkpointing="unsloth",                           # activations offloaded: fits a 16 GB GPU
)
IS_GEMMA = "gemma" in MODEL.lower()
if IS_GEMMA:
    from unsloth.chat_templates import get_chat_template
    tokenizer = get_chat_template(tokenizer, chat_template="gemma-4")   # non-thinking template for small Gemma 4
TOK = getattr(tokenizer, "tokenizer", tokenizer)  # text tokenizer under a multimodal processor
TOK.padding_side = "left"                           # batched generation
print(f"GPU memory after loading: {torch.cuda.memory_allocated() / 2**30:.1f} GB")"""

DATA = r"""def chat(prompt, answer=None):
    msgs = [{"role": "user", "content": prompt}]
    if answer is not None:
        msgs.append({"role": "assistant", "content": answer})
    kw = {} if IS_GEMMA else {"enable_thinking": False}
    text = tokenizer.apply_chat_template(msgs, tokenize=False, add_generation_prompt=answer is None, **kw)
    return text.removeprefix("<bos>")  # the trainer adds <bos> itself

from datasets import Dataset
train_ds = Dataset.from_list([{"text": chat(r["prompt"], r["completion"])} for r in train])
print(train_ds[0]["text"][:600])"""

GENERATE = r"""@torch.no_grad()
def generate(prompts, batch=None, max_new_tokens=1024):
    # Greedy decoding in batches; halves the batch on out-of-memory. Returns (texts, ms per prompt).
    batch = batch or GEN_BATCH
    FastModel.for_inference(model)
    outs, t0, i = [], time.time(), 0
    while i < len(prompts):
        chunk = prompts[i:i + batch]
        try:
            enc = TOK([chat(p) for p in chunk], return_tensors="pt", padding=True, add_special_tokens=True).to("cuda")
            gen = model.generate(**enc, max_new_tokens=max_new_tokens, do_sample=False, use_cache=True)
        except torch.cuda.OutOfMemoryError:
            torch.cuda.empty_cache()
            if batch == 1:
                raise
            batch = max(1, batch // 2)
            print("generation out of memory; batch size", batch)
            continue
        outs += TOK.batch_decode(gen[:, enc["input_ids"].shape[1]:], skip_special_tokens=True)
        i += len(chunk)
    FastModel.for_training(model)
    return outs, (time.time() - t0) * 1000 / max(1, len(prompts))

def evaluate(rows, outputs):
    return mean_scores([score(o, r.get("gold") or json.loads(r["completion"])) for r, o in zip(rows, outputs)])

RESULTS_DIR = f"{WORK}/sketch2app_llm_results_{TAG}"
def package():
    # The small results zip: adapter, predictions, metrics. Rewritten after every stage that adds to it.
    shutil.rmtree(RESULTS_DIR, ignore_errors=True); os.makedirs(RESULTS_DIR)
    for name in os.listdir(OUT_DIR):
        src = os.path.join(OUT_DIR, name)
        if name == "adapter" or name.endswith((".json", ".jsonl")):
            (shutil.copytree if os.path.isdir(src) else shutil.copy)(src, os.path.join(RESULTS_DIR, name))
    print("wrote", shutil.make_archive(RESULTS_DIR, "zip", RESULTS_DIR))"""

TRAIN = r"""from transformers import TrainerCallback
from trl import SFTTrainer, SFTConfig
from unsloth.chat_templates import train_on_responses_only

STATE = f"{CKPT_DIR}/early_stop.json"

class TreeSimilarityEarlyStop(TrainerCallback):
    # Every EVAL_EVERY steps: generate EVAL_SAMPLES val specs, score tree similarity, keep the best adapter,
    # stop after PATIENCE checks without improvement. The state is saved, so a resumed run continues it.
    def __init__(self):
        s = json.load(open(STATE)) if os.path.exists(STATE) else {}
        self.best, self.bad, self.history = s.get("best", -1.0), s.get("bad", 0), s.get("history", [])
        self.finished = s.get("finished", False)
    def save(self):
        json.dump({"best": self.best, "bad": self.bad, "history": self.history, "finished": self.finished},
                  open(STATE, "w"), indent=1)
    def on_step_end(self, args, state, control, **kw):
        if state.global_step % EVAL_EVERY or any(h["step"] == state.global_step for h in self.history):
            return
        outs, _ = generate([r["prompt"] for r in val[:EVAL_SAMPLES]])
        m = evaluate(val[:EVAL_SAMPLES], outs)
        self.history.append({"step": state.global_step, **m}); print(self.history[-1])
        if m["json_valid"] < 0.5:
            print("WARNING: under half of the validation outputs are valid JSON. The generation path is broken, "
                  "so these scores and the saved 'best' adapter are not meaningful. Stop the run and check GEN_BATCH.")
        if m["tree_similarity"] > self.best:
            self.best, self.bad = m["tree_similarity"], 0
            model.save_pretrained(f"{OUT_DIR}/adapter"); tokenizer.save_pretrained(f"{OUT_DIR}/adapter")
        else:
            self.bad += 1
            control.should_training_stop = self.bad >= PATIENCE
        self.finished = bool(control.should_training_stop)
        self.save()

def make_trainer(batch, accum):
    t = SFTTrainer(
        model=model, tokenizer=tokenizer, train_dataset=train_ds, callbacks=[early],
        args=SFTConfig(dataset_text_field="text", max_length=MAX_LEN, per_device_train_batch_size=batch,
                       gradient_accumulation_steps=accum, num_train_epochs=EPOCHS, learning_rate=LR,
                       warmup_steps=20, lr_scheduler_type="cosine", optim="adamw_8bit", weight_decay=0.01,
                       logging_steps=10, save_strategy="steps", save_steps=EVAL_EVERY, save_total_limit=1,
                       seed=SEED, report_to="none", output_dir=f"{CKPT_DIR}/trainer"),
    )
    if IS_GEMMA:
        return train_on_responses_only(t, instruction_part="<|turn>user\n", response_part="<|turn>model\n")
    return train_on_responses_only(t, instruction_part="<|im_start|>user\n", response_part="<|im_start|>assistant\n")

early = TreeSimilarityEarlyStop()
if EVAL_ONLY:
    from peft import set_peft_model_state_dict
    from safetensors.torch import load_file
    adapter_files = glob.glob("/kaggle/input/**/adapter/adapter_model.safetensors", recursive=True)
    if not adapter_files:
        raise FileNotFoundError("EVAL_ONLY needs a dataset attached with a folder named adapter/ "
                                "holding adapter_model.safetensors and adapter_config.json")
    set_peft_model_state_dict(model, load_file(adapter_files[0]))
    print("loaded", adapter_files[0], "- training skipped")
elif early.finished:
    print("training already finished; best validation tree similarity", early.best)
else:
    batch, accum = BATCH, GRAD_ACCUM
    while True:
        trainer = make_trainer(batch, accum)
        resume = bool(glob.glob(f"{CKPT_DIR}/trainer/checkpoint-*"))
        try:
            trainer.train(resume_from_checkpoint=resume)
            break
        except torch.cuda.OutOfMemoryError:
            if batch == 1:
                raise
            del trainer; torch.cuda.empty_cache()
            batch, accum = batch // 2, accum * 2   # same effective batch, less memory
            print(f"training out of memory; retrying with batch {batch} x accumulation {accum}")
    early.finished = True; early.save()
json.dump(early.history, open(f"{OUT_DIR}/val_history.json", "w"), indent=1)"""

TEST = r"""# Load the chosen adapter (best by validation tree similarity; in EVAL_ONLY mode it was loaded before training was
# skipped), generate the test specs, save and package them.
from peft import set_peft_model_state_dict
from safetensors.torch import load_file
if not EVAL_ONLY:  # the evaluate-only run loaded its adapter above
    set_peft_model_state_dict(model, load_file(f"{OUT_DIR}/adapter/adapter_model.safetensors"))
metrics_path = f"{OUT_DIR}/metrics.json"
results = json.load(open(metrics_path)) if os.path.exists(metrics_path) else {}
results.update({"model": MODEL, "train_examples": len(train), "best_val_tree_similarity": None if EVAL_ONLY else early.best, "eval_only": EVAL_ONLY,
                "gen_batch": GEN_BATCH})
for cond, rows in tests.items():
    if f"finetuned_{cond}" in results:
        continue  # already done in an earlier session
    outs, ms = generate([r["prompt"] for r in rows])
    with open(f"{OUT_DIR}/predictions_finetuned_{cond}.jsonl", "w", encoding="utf-8") as f:
        for r, o in zip(rows, outs):
            f.write(json.dumps({"id": r["id"], "output": o, "ms": ms}) + "\n")
    results[f"finetuned_{cond}"] = {**evaluate(rows, outs), "ms_per_sample": ms}
    json.dump(results, open(metrics_path, "w"), indent=1)
    print(cond, results[f"finetuned_{cond}"])
package()   # the important part is safe from here on"""

FEWSHOT = r"""# Baseline: the same base model without the adapter, prompted with 3 solved examples (few-shot).
if RUN_FEWSHOT:
    shots = sorted(train, key=lambda r: len(r["prompt"]) + len(r["completion"]))[:3]
    prefix = "".join(f"Example input:\n{s['prompt']}\nExample output:\n{s['completion']}\n\n" for s in shots)
    with model.disable_adapter():
        for cond, rows in tests.items():
            if f"fewshot_{cond}" in results:
                continue
            outs, ms = generate([prefix + "Now this input:\n" + r["prompt"] for r in rows], batch=max(1, GEN_BATCH // 2))
            with open(f"{OUT_DIR}/predictions_fewshot_{cond}.jsonl", "w", encoding="utf-8") as f:
                for r, o in zip(rows, outs):
                    f.write(json.dumps({"id": r["id"], "output": o, "ms": ms}) + "\n")
            results[f"fewshot_{cond}"] = {**evaluate(rows, outs), "ms_per_sample": ms}
            json.dump(results, open(metrics_path, "w"), indent=1)
            print(cond, results[f"fewshot_{cond}"])
    package()"""

GGUF = r"""# LAN mode: a q4_k_m GGUF for llama.cpp on the laptop (about 5 GB; Unsloth builds llama.cpp the first time).
# On the laptop's 4 GB GPU it runs split between GPU and CPU: --gpu-layers in s2a.layout.server.
# Built in /tmp (the export writes ~16 GB of intermediate files); only the final .gguf is kept.
if EXPORT_GGUF:
    try:
        model.save_pretrained_gguf("/tmp/gguf", tokenizer, quantization_method="q4_k_m")
        os.makedirs(f"{OUT_DIR}/gguf", exist_ok=True)
        for g in glob.glob("/tmp/gguf/**/*.gguf", recursive=True):
            if "q4_k_m" in g.lower():
                shutil.copy(g, f"{OUT_DIR}/gguf/")
        print(os.listdir(f"{OUT_DIR}/gguf"))
    except Exception as e:  # never lose the results above to an export problem
        print("GGUF export failed:", repr(e))
    finally:
        shutil.rmtree("/tmp/gguf", ignore_errors=True)"""

LITERT = r"""# On-device: merged 16-bit model -> LiteRT-LM bundle (litert-torch needs Linux; Kaggle/Colab are).
if EXPORT_LITERTLM:
    try:
        model.save_pretrained_merged(MERGED_DIR, tokenizer, save_method="merged_16bit")
        !pip install -q "litert-torch-nightly==0.10.0.dev20261009" "litert-lm==0.18.0"
        !litert-torch export_hf --model={MERGED_DIR} --output_dir=/tmp/litertlm --externalize_embedder
        shutil.copytree("/tmp/litertlm", f"{OUT_DIR}/litertlm", dirs_exist_ok=True)
        print(os.listdir(f"{OUT_DIR}/litertlm"))
    except Exception as e:
        print("LiteRT-LM export failed:", repr(e))
    finally:
        shutil.rmtree(MERGED_DIR, ignore_errors=True); shutil.rmtree("/tmp/litertlm", ignore_errors=True)"""

FINISH = r"""# Done. Download the results zip (and, if wanted, the gguf/ and litertlm/ folders).
package()
print("results zip:", f"{RESULTS_DIR}.zip")
if not ON_KAGGLE:
    try:
        from google.colab import files
        files.download(f"{RESULTS_DIR}.zip")
    except Exception:
        pass
# Back on the laptop (repo root, project venv):
#   python -m s2a.layout.import_run <path to sketch2app_llm_results_gemma-4-E4B.zip> --name gemma4_e4b
# It scores finetuned/fewshot x gold/recognizer on the same samples as the other rows and rebuilds
# docs/results.md. LAN mode with the GGUF:
#   python -m s2a.layout.server --backend llamacpp --model <the .gguf> --gpu-layers 20
# Phone: powershell -ExecutionPolicy Bypass -File scripts/push_model.ps1 -Model <the .litertlm>"""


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
    "cells": [md(MD_INTRO), code(CONFIG), code(PREFLIGHT), code(INSTALL), code(SETUP), code(LOAD), code(DATA), code(GENERATE),
              code(TRAIN), code(TEST), code(FEWSHOT), code(GGUF), code(LITERT), code(FINISH)],
}
for c in nb["cells"]:
    c["id"] = f"cell-{nb['cells'].index(c)}"
OUT.write_text(json.dumps(nb, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
print("wrote", OUT)
