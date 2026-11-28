---
num: 12
part: Part F · Layout
title: Running the model, and the E4B saga
lead: A model can be wrong, slow or missing. This chapter covers the safety policy that makes that survivable, the two ways to host the model (laptop LAN, on-device), and the full story of getting Gemma 4 E4B trained and scored on a free GPU, including the bug that cost a Kaggle run.
---

## The inference policy: generate, validate, repair, retry, fall back

`LlmLayoutEngine` (`app/lib/layout/llm_layout.dart`) is identical for LAN and on-device mode. The generator is pluggable; the policy is not.

![The layout stage's safety net. A bad model output never reaches the user: it is repaired, retried more conservatively, and finally replaced by the rule-based result.](figures/fig_layout_flow.svg){w=100%}

1. **Build the prompt** from the element list (the format the model was trained on).
2. **Attempt 1 at temperature 0.3**, a little randomness. Run the output through `repairSpec`.
3. If a valid spec results, accept it (the debug overlay records the repairs applied and how many attempts it took).
4. **Attempt 2 at temperature 0 (greedy)**, the most conservative decode (`topK = 1` on device).
5. If both fail, or the whole stage exceeds **30 seconds**, the pipeline falls back to the **rule-based layout**. The result is labelled "(fallback)" in the timing chips, so the user is told.

:::why Why not just trust the model
Small language models fail in *predictable* ways, and a closed-vocabulary target makes those failures fixable. Re-running at temperature 0 is a cheap second chance; falling back to rules guarantees a result. The policy turns "the model is sometimes wrong" from a product failure into a quality difference.
:::

### What `repairSpec` fixes

Each fix is recorded, so the evaluation can report how often repair was needed.

| Layer | Fix |
|---|---|
| **Extract** | strip prose or a code fence around the JSON (take from the first `{` to the last `}`) |
| **Syntax** | remove trailing commas (`,}` `,]`); **close unbalanced brackets** left open when generation hit the token limit (a string-aware scan: it knows whether a bracket is inside a string); drop a dangling tail after the last complete value |
| **Structure** | drop nodes of an unknown type; drop unknown keys; **unwrap a list/grid nested inside a repeated item** (the `nesting` rule); a `radio` with fewer than 2 options becomes a `check`; remove `go` links to screens that do not exist; drop an invalid app bar / bottom nav / FAB (one kind at a time) |
| **Give up** | anything still invalid returns "no spec", and the caller retries or falls back |

:::gotcha A one-word Dart trap
The trailing-comma fix is written with `replaceAllMapped`, not `replaceAll`: in Dart, `replaceAll` with the replacement `$1` inserts the **literal text** `$1`, not the captured group. The comment in `repair.dart` says so; it is exactly the kind of bug that passes every test with simple inputs.
:::

## Hosting option 1: the laptop on the same Wi-Fi (LAN mode)

`python -m s2a.layout.server --backend llamacpp --model <file.gguf>` starts a small **Flask** server.

| | |
|---|---|
| **API** | `POST /generate {"prompt", "temperature", "max_tokens"}` → `{"output", "ms"}`; `GET /health` → backend and model name |
| **Backends** | `llamacpp` (a GGUF file; the normal one), `transformers` (a merged Hugging Face model, optionally 4-bit), `echo` (a test backend that returns the prompt's last line, so the HTTP contract is testable without a model) |
| **Division of labour** | the server **only hosts the model**; the *app* builds the prompt and does validation, repair, retries and fallback, so LAN and on-device behave identically |
| **Constrained decoding** | with llama.cpp the request carries the spec's **JSON Schema** (`response_format`), which llama.cpp turns into a **GBNF grammar**; the decoder can then *only* emit tokens that keep the output schema-valid, so syntax errors and unknown node types are impossible |
| **Placement** | `--gpu-layers N` puts N layers on the GPU (−1 = all): the E4B GGUF is **~5 GB**, more than the laptop GPU's 4 GB, so layers are split between GPU and CPU |
| **Security** | binds to `0.0.0.0` on port 8765 with **no authentication**: use it on a private network only |

## Hosting option 2: on the phone (LiteRT-LM)

| Piece | Detail |
|---|---|
| **Runtime** | **LiteRT-LM**, Google's on-device LLM runtime, through the Flutter plugins `flutter_edge_ai` 2.1.1 and `flutter_edge_ai_litertlm` 1.11.0 (MIT) |
| **Model file** | a `.litertlm` bundle, **not inside the APK** (gigabytes): pushed once with `scripts/push_model.ps1` to the app's external files folder (`…/Android/data/dev.sketch2app.sketch2app/files/models/layout.litertlm`), so it works offline and can be swapped without rebuilding |
| **Requirements** | Android **11+** (`minSdk 30`), **arm64-v8a** only; the stock E4B bundle is **3.0–3.7 GB**, so phones with about **8 GB of RAM** |
| **Context** | `maxTokens = 4096` is the *whole* context window (prompt + answer), not the reply length; the reply is capped at 1,536 tokens |
| **Sampling** | T 0.3, top-K 40; the retry uses T 0 with top-K 1 (greedy) |
| **Conversion** | fine-tuned model → merged → `litert-torch export_hf … --externalize_embedder` → `.litertlm`. `litert-torch` runs only on **Linux**, so the conversion lives in the Kaggle notebook |
| **Known risk** | an upstream issue (#1013) reports a fine-tuned Gemma 4 E2B export that loads but **loses fidelity** against the Hugging Face model; the plan is to **measure parity on our own validation set before trusting it** |

LiteRT-LM has no JSON-schema grammar API (only constrained decoding for tool calls), which is why the validate → repair → retry → fallback policy exists rather than relying on the decoder.

:::viva Viva
**What happens when the LLM outputs invalid JSON?** Validate → repair (strip prose, close truncated JSON, remove trailing commas, drop unknown keys and types, fix one-option radios, drop dangling links) → retry at temperature 0 → rule-based layout. In LAN mode with llama.cpp the decoding itself is grammar-constrained to the schema.

**How is it offline?** The recognizer ships in the APK; ML Kit's pack is downloaded once; the layout model is pushed to the phone; every stage has an offline rule-based fallback, and the rules need nothing at all.
:::

## The Gemma 4 E4B saga

This section is a chronology, because it contains the project's most instructive failure, and examiners like to hear how you debug.

### The plan (2026-10-27)

Qwen3.5-0.8B did not beat the rules, so the next candidate was Gemma 4 E4B. The notebook (`notebooks/layout_sft.ipynb`, generated by `make_layout_sft.py`) was rewritten for a **free Kaggle T4**: QLoRA with Unsloth + TRL, batch 2 × accumulation 8 (halved automatically on out-of-memory), a **checkpoint every 100 steps** plus the early-stopping state so a disconnect costs only the steps since the last one, results zipped **before** the optional few-shot baseline and exports, large exports built in `/tmp` (the merged 16-bit model is about 16 GB).

### The first Kaggle run (2026-11-05 to 07)

Training **finished: 500/500 steps, loss 1.12 → 0.0889** (Qwen's final loss was 0.0958). Then testing went wrong:

| Observation | Number |
|---|---|
| Prompts that needed **no padding** produced valid JSON | **34 of 38** |
| Prompts that **needed padding** (batched with left padding) | **35 of 262** valid |
| Qwen, batched in exactly the same way | 256 of 262 valid |
| Test generation speed at batch 8 | ~46 s per spec |

The session ended during the second test set, and because predictions were written only **at the end**, the partial results were lost. The downloaded `results.zip` is unusable for scoring.

### The diagnosis

**Padding.** When several prompts of different lengths are generated together, the shorter ones are padded (on the left, for generation) so all rows have equal length, and a mask tells the model to ignore the padding. Done correctly, the output for a prompt must not depend on what it is batched with. For Gemma 4 E4B in this setup it did.

**Not training.** Almost every training batch (size 2) contained a padded sample, yet the loss fell to 0.0889, so the *training* forward pass was fine; the bug is confined to **generation**.

**Not isolated further.** A test with a tiny random Gemma 4 model in stock `transformers` did not show the break, so the cause lies elsewhere in the Unsloth / low-precision generation path (the T4 runs this model in float32 because float16 does not work for Gemma 4). The exact root cause was **not pinned down**, and the project did not need it: **batch size 1 avoids the problem** (no padding at all). The notebook now generates **one prompt at a time** (`GEN_BATCH = 1`) and warns loudly if outputs are not valid JSON.

**`<bos>`.** Gemma's tokenizer here adds **no `<bos>` token**, and the chat text had it stripped; training and generation therefore match (checked: the generation prompt is an exact token prefix of the training text on 300 of 300 real training rows). A future retrain should decide this deliberately.

:::why The lesson that changed the process
One run produced a good training and a spoiled evaluation, and the partial outputs could not be recovered because they were saved only at the end. Three process rules followed: **check inputs before anything slow**, **save every result the moment it exists**, and **stop automatically when the output is obviously bad** instead of burning GPU hours.
:::

### The evaluation-only notebook (2026-11-07)

Training did not need repeating: the adapter (`checkpoint-500`, 139.6 MB, SHA-256 `0b91269c…`) was in hand. `notebooks/layout_eval_e4b.ipynb` scores it alone, with a failure costing minutes, not hours:

| Safeguard | What it does |
|---|---|
| **Preflight** (seconds, before `pip` or any model download) | checks the GPU, internet, the data bundle, and that the adapter file's **SHA-256** matches, and reports *all* problems at once |
| **Pinned libraries** | the exact versions that worked in the first run (`unsloth 2026.10.3`, `transformers 5.17.0`, `trl 1.13.0`, `peft 0.21.2`, `bitsandbytes 0.50.2`) |
| **Adapter verification** | loads the adapter and checks **every tensor** against the model (`Adapter verified: all 516 tensors are in the model`), so a silent mismatch cannot score the *untrained* base model |
| **One prompt at a time** | no padding |
| **Interleaved conditions** | gold-input and recognizer-input outputs advance together, so a cut-off run still covers the same samples for both |
| **Flush per spec** | every output is written to disk the moment it exists |
| **Quality gate** | after 20 outputs, if fewer than **50%** are valid JSON the run stops itself and writes its zip |
| **Time budget** | stops at **8.5 hours** and scores what finished |

It was tested on the laptop by running its real code against a tiny stand-in model with the real tokenizer, chat template, data and metrics, through **every ending** (14 checks), and its results zip was passed through `import_run`. What could *not* be tested locally: the Kaggle install, loading the real model on the T4, and real generation speed.

### The evaluation run (2026-11-09)

The log (read through the browser while it ran) showed: `GPU OK` (Tesla T4), `Internet OK`, `Bundle OK`, `Adapter OK`,
`PREFLIGHT OK`, **`Adapter verified: all 516 tensors`**, `Prompt format OK` (first tokens 105, 2364, 107, 34339: no
`<bos>`), and the model loaded in **2.8 minutes** using **10.3 GB**.

It then generated for its full **8.5-hour budget** and stopped there, as designed, after **255** gold-input and
**254** recognizer-input samples of 300, at **59.8 s per spec** on average (47.7 s median; the first sample's 39 s was
optimistic). Valid JSON ended at 97%, far above the quality gate's 50%, so the run stopped only for time. The results
zip came back and `import_run` re-scored every output on the laptop with the project's own metric code; the numbers
matched the notebook's own (tree similarity 0.835 with gold input, 0.813 with recognizer input).

Because the Gemma rows cover 255 / 254 samples and the Qwen rows 300, the comparison is made on the same samples,
paired, with bootstrap intervals:

```text
python -m s2a.layout.import_run sketch2app_llm_results_gemma-4-E4B.zip --name gemma4_e4b
python -m s2a.layout.compare --input gold --pred finetuned_gemma4_e4b=<gemma jsonl> --pred finetuned_qwen=<qwen jsonl>
```

The outcome (chapters 11 and 16): Gemma's raw outputs are level with the rules; with the rules as fallback, which is
how the app runs it, they beat rules alone by +0.041 tree similarity (interval +0.027 to +0.056). The 38-sample preview
from the first run (E4B 0.673 vs rules 0.770) had suggested the opposite; it was a poor guide, because those 38 were the
longest prompts. End to end with Gemma's outputs, 190 of 200 sketches rendered before any fallback, and 20 of 20
exports pass `flutter analyze`.

:::viva Viva
**Why does the Gemma row cover only 255 of 300 samples?** Generation ran one prompt at a time at about a minute per spec on a free T4 (float32), and the evaluation notebook stops at an 8.5-hour budget so that it always finishes inside Kaggle's session limit and writes its results. It covered the first 255 (gold input) and 254 (recognizer input) samples, and every comparison is made on exactly those samples (`s2a.layout.compare`), so no method is scored on different data.

**What is padding and why can it break a model?** Batching prompts of different lengths requires filling the shorter ones with pad tokens plus an attention mask so the model ignores them. If any part of the stack mishandles the mask or positions, a padded prompt gets a different (worse) answer than the same prompt alone.
:::

:::remember Remember
- Policy: **generate (T 0.3) → repair → validate → retry (T 0) → rule-based fallback**; 30 s stage timeout; every fix is logged.
- **LAN:** Flask + llama.cpp with **schema-constrained (GBNF) decoding**; the app does everything else. **On-device:** LiteRT-LM via `flutter_edge_ai`, `.litertlm` pushed with adb, Android 11+, arm64.
- **E4B saga:** trained fine (loss 1.12 → 0.0889); evaluation broke on **left-padding batched generation** (35/262 vs 34/38 valid); fix = **one prompt at a time**; process fixes = preflight, save per spec, quality gate.
- Scoring run (2026-11-09): ran to the **8.5 h** cap, **255 / 254** samples, ~**60 s** per spec; raw ≈ rules, **with fallback +0.041** (chapters 11, 16).
:::
