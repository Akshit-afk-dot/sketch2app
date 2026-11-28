---
num: 11
part: Part F · Layout
title: The layout language models
lead: What the language model is asked to do, what a prompt looks like, how Gemma 4 E4B and Qwen3.5-0.8B were fine-tuned with LoRA and 4-bit quantisation on a free GPU and a 4 GB laptop, every hyper-parameter, and the honest result so far.
---

## The task

The language model replaces the rule-based layout builder. It reads a *compact text description of the element list* and writes the **canonical UI spec** as JSON.

```text
INPUT (the prompt; produced by prompt.py / prompt.dart)
Convert these sketch elements to a Sketch2App UI spec v1 (canonical JSON only).
S1
1 appbar 0,0,100,8 "Items"
2 card 6,12,88,22
3 img 9,14,30,16
4 text 46,20,40,4 "Item"
5 listmark 92,22,6,4 "x5"
L 2>S2
S2
6 heading 8,6,50,5 "Detail"
7 btn 8,60,84,7 "Buy"

OUTPUT (the completion)
{"v":1,"screens":[{"id":"items","title":"Items","appbar":{...},"body":{"t":"list","n":5,...}}, ...]}
```

*(The prompt is an illustrative hand-made example in the real format; coordinates are invented.)*

### The prompt format, and why it looks like this

Defined once in Python (`prompt.py`) and once in Dart (`prompt.dart`), checked against shared fixtures (`spec/fixtures/prompt/`):

- **Integer percentages** of the screen frame (x, y, width, height). The model sees a resolution-independent layout in a few tokens (**about 8 tokens per element**).
- **Reading order** per screen (rows top to bottom, left to right), **renumbered 1…N**, so ids are short and stable.
- **Arrows are resolved before the model sees them**: `L 2>S2` means "element 2 links to screen 2". Finding which element an arrow starts on and which frame it points into is **deterministic geometry**, not something an LLM should have to learn.
- Text is cleaned: quotes replaced, whitespace collapsed, at most 40 characters.
- Percentages are rounded with a `half_up` function, because Python's `round()` is round-half-to-even and Dart's is half-away-from-zero: a one-character difference between the two languages would make the prompts, and so the model's input, disagree.

:::why Why a language model at all, when the rules score higher on synthetic data?
Three honest reasons. (1) The rules encode *my* guesses about layout in hand-written thresholds; a model can absorb layout conventions from data, including ones nobody wrote down. (2) The rules are tuned to the legend as drawn by the synthetic generator; real people's sketches are where fixed thresholds break, and a model fine-tuned on recognizer-noisy input can degrade gracefully. (3) It is an ML project: a fine-tuned on-device language model is the second major learned component. On synthetic data the evidence is now in (below): a fine-tuned model alone is level with the rules, and the model with the rules as fallback beats rules alone. The decisive evidence, real people's sketches, is still **pending**. Until then the app ships rules as the default and the LLM as an option, with validation, repair, retry and the rules as fallback, so a weaker model never costs the user a result.
:::

## The training data

Built by `sft_data.py` from the same specs as the recognizer data:

- **Target (completion)** = the gold spec in canonical JSON.
- **Input (prompt)** = the gold *element list*, **deliberately corrupted** to look like real recognizer output (`noise.py`). The corruption replays the **measured** errors of the trained recognizer on 1,000 validation sketches: per-type **miss rates** (e.g. `para` 6.6%, `card` 6.0%, `text` 2.4%), **confusions** between types, **false positives** (0.162 spurious elements per sketch, the most common being `text` 41% and `para` 18%), **box jitter** (standard deviation 0.62% of the frame width), plus handwriting typos (character error rate **8%**) and a **5%** chance a label is missing altogether.
- **20% of training inputs stay clean**; the rest get noise at a random strength between **0.5× and 1.5×**, so the model also learns the noise-free mapping and does not overfit to one noise level.
- Examples longer than **2,048 − 32** tokens are dropped and counted.

Result: **33,269** training examples (6,550 clean, 26,719 noisy; 292 dropped as too long) and **498** validation examples. **4,000** (shuffled with seed 1234) are used for each fine-tuning run, 2 epochs, so the two LLMs are directly comparable.

:::why Why noisy inputs
At test time the input comes from the recognizer and the handwriting reader, which make mistakes. If the model only ever saw *perfect* element lists in training, it would never learn to recover from a missing button or a mislabelled input. Measured errors are replayed instead of invented ones. A caveat is recorded in the code: these rates come from *synthetic* validation sketches and so understate real-sketch errors; once Collect-mode data exists they are re-measured and the data rebuilt. The 8% character error rate is an **assumption** until re-measured on real ML Kit output.
:::

## The two models

| | **Gemma 4 E4B** (primary) | **Qwen3.5-0.8B** (fallback) |
|---|---|---|
| Maker, licence | Google, **Apache-2.0**, ungated | Alibaba, **Apache-2.0**, ungated |
| Hugging Face id | `unsloth/gemma-4-E4B-it` (Unsloth's mirror of `google/gemma-4-E4B-it`) | `Qwen/Qwen3.5-0.8B` |
| Size | **≈4 B effective** parameters, **8.0 B stored** (7.996 B) | 0.87 B parameters |
| Architecture facts visible in the trained adapter | **42 layers**, hidden size **2,560**, MLP width **10,240**, grouped-query attention (queries project to 2,048, keys and values to 512) | |
| Chat format | `<|turn>user\n…<turn|>\n<|turn>model\n`; **no `<bos>` token is added** by its tokenizer | "non-thinking" chat template (`enable_thinking=False`) |
| Trained | on a **free Kaggle T4 (16 GB)**, QLoRA, Unsloth + TRL | on the **4 GB laptop GPU**, QLoRA, a custom PyTorch loop |
| On a phone | `.litertlm` 3.0–3.7 GB, needs ≈ 8 GB RAM | a much smaller `.litertlm`; fits phones with less RAM |
| Status | **scored** (results below) | **scored** (results below) |

### What "E4B" means

The "E" stands for **effective** parameters. Gemma 4's small models store a large amount of their weights as **per-layer embeddings**: lookup tables consulted per token per layer. Looking a row up costs memory, not arithmetic, so the *compute* of the model behaves like a ~4 B-parameter transformer although about 8 B numbers are stored (the 4-bit repository is 11 GB because those tables stay in 16-bit precision). That is why "4 B" and "8 B" are both correct, and why the model needs more *storage* than its speed suggests. (E2B is the same design at 2 B effective / 5.12 B stored; it was the first plan.)

:::gotcha Which Gemma, and why not E2B
Switched from E2B to E4B on 2026-10-27, because the 0.8 B model did not beat the rules and the next step up was the natural candidate. The cost is real: E4B cannot be fine-tuned on a 4 GB GPU (hence Kaggle), its q4_k_m GGUF is about **5 GB** (more than the laptop GPU's memory, so LAN mode splits layers between GPU and CPU), and on a phone it needs about 8 GB of RAM.
:::

## Fine-tuning without retraining everything

### Full fine-tuning is impossible here

Updating all 8 billion stored parameters needs the weights, a gradient for each, and two more numbers per parameter for the optimiser (Adam's running averages): many tens of gigabytes, which neither a 4 GB laptop nor a 16 GB T4 has.

### LoRA: learn a small correction instead

**Low-Rank Adaptation** freezes a weight matrix `W` (shape d × k) and learns a *correction* `ΔW = (α / r) · B · A`, where `A` is r × k and `B` is d × r, with a small **rank** r:

```text
output = W·x  +  (α / r) · B·(A·x)
          └ frozen ┘   └ trained: r(d + k) numbers instead of d·k ┘
```

At the start `B = 0`, so `ΔW = 0` and the model behaves exactly like the pretrained one; training moves `B` and `A`.

- **Our settings:** `r = 16`, `α = 32`, so the correction is scaled by `α/r = 2`. Dropout 0, no bias terms.
- **A real example:** one MLP matrix in Gemma 4 E4B is 2,560 × 10,240 = **26,214,400** numbers. Its adapter is `A` 16 × 2,560 plus `B` 10,240 × 16 = **204,800**: 0.78% of the matrix.
- **Where:** all attention matrices (`q k v o`) and all MLP matrices (`gate up down`) of the **language** layers (vision layers off). The saved adapter has **516 tensors**, 258 `A`/`B` pairs, and **34,881,536 trainable parameters**, stored in float32 (**139.6 MB**): about **0.44%** of the stored parameters. Keys and values have adapters in only 24 of the 42 layers, so the later layers presumably reuse earlier layers' keys and values (a property of this model family; not checked against the model card).
- **Afterwards** the correction can be **merged** into `W` (`W' = W + ΔW`), so deployment has no extra cost. The GGUF and `.litertlm` exports are built from the merged model.

:::tip Intuition
A big model is a huge, finely tuned instrument. Fine-tuning every string would be expensive and might detune it. LoRA clips on a small adjustable attachment to each string, with just 16 knobs per attachment, and learns settings that make the instrument play *our* tune. The instrument itself is untouched.
:::

### QLoRA: shrink the frozen part to 4 bits

**QLoRA** keeps the frozen base weights in **4-bit NF4** ("NormalFloat 4": 16 levels placed at the quantiles of a normal distribution, which suits weights that are roughly normally distributed, with a scale per block of weights), dequantises them to higher precision *on the fly* for each matrix product, and trains only the LoRA matrices (which are in higher precision). Memory falls to roughly a quarter. After loading, E4B occupies **10.3 GB** on the T4 (from the evaluation run's log); Qwen3.5-0.8B fits in **under 2 GB** of the laptop GPU with the custom loop.

### The recipe

| Setting | Gemma 4 E4B (Kaggle notebook) | Qwen3.5-0.8B (`train_local.py`) |
|---|---|---|
| Training examples × epochs | 4,000 × 2 = 500 optimiser steps | 4,000 × 2 = 500 steps |
| Effective batch | **16** (2 per device × 8 accumulation; halved automatically on out-of-memory) | **16** (1 × 16) |
| Learning rate | **2e-4**, 20 warmup steps, **cosine** | 2e-4, 20 warmup steps, cosine |
| Optimiser | AdamW 8-bit (bitsandbytes), weight decay 0.01 | AdamW, weight decay 0 |
| Loss on | **the answer only** (`train_on_responses_only`) | the answer only (logits are computed only at completion positions) |
| Maximum sequence | 2,048 tokens | 2,048 |
| Memory tricks | 4-bit base, Unsloth gradient-checkpointing offload | 4-bit base, **chunked loss** (256 positions at a time, checkpointed): the 248k-entry vocabulary logits are never built for the prompt |
| Validation | every **100** steps, generate 32 validation specs, score tree similarity | every **50** steps |
| Early stopping | stop after **3** checks without improvement; best adapter kept | same |
| Seed | 1234 | 1234 |
| Checkpoints | every 100 steps + the early-stopping state, so a disconnect costs only the steps since the last one | on every validation; `--resume` re-warms the learning rate for 10 steps because the optimiser state is fresh |

:::why Why these choices
- **Early stopping on tree similarity, not loss.** The model is selected by the metric we report. Loss can keep improving while generated specs stop improving.
- **Loss on the answer only.** The prompt is given; learning to *reproduce* an element list wastes capacity and can blunt the model's ability to follow it.
- **Cosine schedule with warmup, lr 2e-4.** 2e-4 is the standard LoRA learning rate; the schedule is the same family as the recognizer's.
- **Qwen's custom loop.** TRL's `SFTTrainer` installs a fused loss that needs Triton, which PyTorch ships **only on Linux**; the laptop runs Windows. The plain loop is also what makes 4 GB enough (peak 1.7–1.9 GB).
:::

### Libraries

| Library | Role |
|---|---|
| **Unsloth** (2026.10.3) | fast 4-bit loading and fine-tuning for Gemma 4; custom kernels and memory-saving gradient checkpointing |
| **TRL** (`SFTTrainer`) | the supervised-fine-tuning training loop |
| **PEFT** | the LoRA implementation and adapter saving/loading |
| **bitsandbytes** | 4-bit NF4 quantisation and 8-bit AdamW |
| **transformers** | model and tokenizer classes; the chat template |

## Training curves

![Qwen3.5-0.8B: validation tree similarity at each check (runs/layout/qwen35-0.8b-lora-v1/val_history.json). It climbs from 0.34 to 0.76.](figures/chart_qwen_curve.svg){w=76%}

Qwen: validation tree similarity rose **0.345 → 0.544 → 0.581 → 0.677 (step 200) → … → 0.763 (step 500, best)**; the training loss fell from 1.075 at step 10 to a final 0.0958. Gemma 4 E4B (first Kaggle run): **500/500 steps, loss 1.12 → 0.0889**. Gemma's validation checks during that run are not in the repository (the first run's results file is unusable; chapter 12), so the *validation* curve for E4B is not shown.

:::gotcha float32 on the T4
The T4 GPU has no bfloat16 support, and Unsloth's own log says "Using float16 precision for gemma4 won't work! Using float32." So Gemma 4 runs in **float32** on Kaggle's T4. It works, but it is slower and uses more memory than bf16 on newer GPUs; this is likely part of why generation took about a minute per spec there (59.8 s mean, 47.7 s median).
:::

## Results

Two things make a fair comparison less obvious than one table. Gemma's evaluation stopped at its 8.5-hour budget
after **255** (gold input) and **254** (recognizer input) of the 300 samples, and differences of 0.01–0.02 need an
interval before they mean anything. So every method is scored on exactly the same samples, paired, with 95%
bootstrap intervals (`python -m s2a.layout.compare`; how it works is in chapter 13).

| Input (samples) | Method | Tree sim. | Invalid outputs | Δ vs rules (95% CI) | W / L / T | With rules fallback | Δ vs rules (95% CI) |
|---|---|---:|---:|---|---|---:|---|
| Gold (255) | Rule-based builder | **0.819** | 0 | | | | |
| | **Gemma 4 E4B + LoRA** | **0.835** | 9 | +0.017 [−0.007, +0.038] | 110 / 57 / 88 | **0.860** | **+0.041 [+0.027, +0.056]** |
| | Qwen3.5-0.8B + LoRA | 0.807 | 12 | −0.012 [−0.040, +0.014] | 99 / 83 / 73 | 0.844 | +0.025 [+0.009, +0.041] |
| Recognizer (254) | Rule-based builder | **0.808** | 0 | | | | |
| | **Gemma 4 E4B + LoRA** | **0.813** | 11 | +0.005 [−0.020, +0.029] | 106 / 59 / 89 | **0.846** | **+0.038 [+0.024, +0.052]** |
| | Qwen3.5-0.8B + LoRA | 0.800 | 10 | −0.008 [−0.032, +0.014] | 96 / 80 / 78 | 0.828 | +0.020 [+0.006, +0.035] |

![Paired differences from the rule-based builder in tree similarity, on the same samples, with 95% bootstrap intervals. Hollow: the model's raw outputs. Filled: with the rules as fallback for outputs that fail validation, as the app runs it. An interval that crosses zero cannot be told apart from the rules. From docs/results/layout_paired_*_test.json.](figures/chart_paired.svg){w=100%}

On the other metrics the rules still lead on the same samples (`docs/results.md`): with gold input, type F1 0.880 vs
0.872, link F1 0.918 vs 0.855, labels 0.994 vs 0.944; with recognizer input 0.876 vs 0.856, 0.681 vs 0.580, 0.972 vs
0.925. On Qwen's own 300 samples its raw comparison was 0.795 vs 0.814 (gold) and 0.782 vs 0.802 (recognizer): the
same picture.

**How to read it, honestly.**

- **The raw model is level with the rules.** Gemma's raw tree similarity is 0.017 higher with gold input and 0.005
  higher with recognizer input, but both intervals include zero: on 255 samples that is not distinguishable from no
  difference. It wins far more samples than it loses (110 against 57), and loses mostly through *invalid* outputs,
  which score zero (9 of 255, costing it about 0.03 on average).
- **The system the app runs is better than the rules.** The app never shows an invalid output: it validates,
  repairs, retries and falls back to the rules. Measured conservatively (no repair, no retry: the model's spec where it
  validates, the rules' where it does not), Gemma + rules scores 0.860 against 0.819, a gain whose interval excludes
  zero; even Qwen + rules beats rules alone (+0.025). The fallback is not just a safety net; it is what makes the
  language model worth having.
- **Gemma versus Qwen.** On the same samples Gemma leads by +0.029 [−0.001, +0.059] (gold) and +0.014 [−0.015,
  +0.042] (recognizer): consistent, at the edge of significance.
- **What it does not mean.** The rules still lead on element types, links and labels; they are always valid; they take
  about 0.5 ms against about 48 s per spec for Gemma on a T4 (13 s for Qwen on the laptop); and this is synthetic data,
  laid out by a program the rules essentially invert. So the app keeps rules as the default, and real sketches plus
  on-device latency decide whether the LLM becomes the default.

:::viva Viva
**Does the fine-tuned LLM beat the rules?** Raw outputs: not distinguishably (Gemma +0.017 tree similarity on the same 255 samples, 95% interval [−0.007, +0.038]; Qwen −0.012). With the rules as fallback for outputs that fail validation, which is what the app does: yes, Gemma 0.860 vs 0.819 (+0.041, [+0.027, +0.056]). The rules still lead on types, links, labels and speed, and synthetic data favours them; real sketches decide the default.

**What is LoRA?** Freeze the base weights and learn a low-rank correction `ΔW = (α/r)·B·A` with rank 16; here 34.9 M trainable parameters (0.44% of the 8 B stored) instead of all of them.

**What is QLoRA?** LoRA on top of a 4-bit (NF4) quantised frozen base, so a 16 GB T4 can fine-tune an 8 B-stored model.

**Why noisy training inputs?** So the model learns to recover from the recognizer's measured mistakes.

**Why these two models?** Qwen3.5-0.8B is the small model that trains on the laptop itself; Gemma 4 E4B is the larger candidate that runs on LiteRT-LM on phones. Both are Apache-2.0.
:::

:::remember Remember
- The LLM reads a **compact prompt** (percent boxes, reading order, resolved links `L 2>S2`) and writes the **canonical spec**.
- Trained on **noisy element lists** replaying the recognizer's measured errors (20% clean, strength 0.5–1.5×); **4,000 examples × 2 epochs** each.
- **LoRA** r 16, α 32 on all attention + MLP matrices → **34.9 M trainable parameters (0.44%)**; **QLoRA** keeps the base in 4-bit NF4.
- Early stopping and selection by **validation tree similarity**; loss on the **answer only**; lr 2e-4, effective batch 16.
- **Results (same samples):** raw Gemma **0.835** vs rules **0.819** (+0.017, interval includes 0); Qwen 0.807. **With rules fallback:** Gemma **0.860** (+0.041, significant), Qwen 0.844 (+0.025). Rules stay the default (types, links, labels, speed).
:::
