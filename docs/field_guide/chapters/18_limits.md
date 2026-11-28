---
num: 18
part: Part J · Results and defence
title: Limits, ethics and what next
lead: What the system cannot do, where the evidence is weak, the licences and terms it lives under, and the next experiments in the order a sensible person would run them. Saying this yourself, first, is the strongest position in a viva.
---

## What the system cannot do

| Limitation | Why it exists | Consequence |
|---|---|---|
| **Icons are generic** | the legend has no way to say *which* icon you mean | specs use a generic `circle` (plus `menu`, FAB `add`, and `back`/`more` for photos) |
| **No styling** | the spec describes structure and content only: no colours, fonts, spacing, image files | every output uses one Material 3 look |
| **English / Latin script only** | ML Kit's `en-US` pack; non-Latin RICO screens were filtered out | other languages are unsupported |
| **A fixed legend** | free-form sketches are ambiguous; the legend is the target the models and baseline were built for | you have to learn 17 conventions (a one-minute cheat sheet) |
| **Photos: plain or ruled paper, top-down, even light** | the vectorizer and the synthetic photos model only these | squared or coloured paper, strong perspective, drawings touching the edge are unsupported |
| **Photo arrows are fragile** | shafts are cut at crossings and heads fuse | link F1 0.180 on synthetic photos |
| **Tiny marks vanish in photos** | the photo model classes tiny dots as stray marks | e.g. "more" (three dots) is lost |
| **The on-device LLM is heavy** | E4B's `.litertlm` is 3.0–3.7 GB, needs Android 11+, arm64, ~8 GB RAM | on small devices use rules or LAN mode |
| **The LLM is slow** | about 48 s per spec (median) for Gemma 4 E4B on a free T4 in float32; about 13 s for Qwen on the laptop GPU | rules (0.5 ms) stay the default |
| **Android only** | ML Kit plugins and LiteRT-LM are Android (and iOS) specific; no iOS build was done | no iOS |
| **The LAN server has no authentication** | it is a convenience for a private network | use a private network only |

## Where the evidence is weak (threats to validity)

:::why Be the first to say these
1. **Synthetic-to-real gap.** All recognizer and layout numbers except two real photos are on synthetic data. The noise model is a modelling assumption. *Mitigation:* splits by app; the Collect and Photo studies, built and waiting for participants.
2. **Rules' home advantage.** The rules are, in effect, the sketcher run backwards, so synthetic tests favour them. *Mitigation:* report the real-sketch comparison separately, and report the LLM both raw (level with the rules) and with the rules as fallback (better), so neither number stands alone.
3. **Dated source data.** RICO screens come from older Android apps; contemporary designs differ. The element vocabulary is simple enough that this matters little, but it is a bias.
4. **Small test sets for the LLM.** 254–300 samples. Paired bootstrap intervals show which differences are real: the raw LLM-versus-rules gaps are within noise, the with-fallback gains are not.
5. **Assumed handwriting error.** The noise model's 8% character error rate and 5% missing labels are placeholders until re-measured on real ML Kit output.
6. **Handwriting oracle.** End-to-end numbers on the laptop use gold labels; ML Kit's real accuracy and latency are measured only on a device (pending).
7. **Two real photos drove several rules** (tidying, list marks, implied app bar). They are tuned on very little real data.
8. **No ablation of the transformer's context** (same model without cross-stroke attention) was run.
:::

## Ethics, licences and terms

| Item | Terms | What the project does |
|---|---|---|
| **RICO** | no open licence; research terms; researcher accepts responsibility and indemnifies the RICO team and UIUC | RICO files and RICO-derived data stay under `S2A_DATA_ROOT`, never committed; no RICO-derived images in the report; cite Deka et al. (UIST 2017) and Liu et al. (UIST 2018) |
| **Gemma 4, Qwen3.5** | Apache-2.0, ungated | fine-tuned adapters and merged models keep Apache-2.0; the notice and licence text must accompany redistributed weights |
| **Hershey fonts** | free for any purpose provided the acknowledgement accompanies the font data; not converted to NTIS format | acknowledgement recorded in `LICENSES.md`; the font data is not committed |
| **ML Kit** | Google APIs / ML Kit terms (the Flutter plugins are MIT) | used as is, offline after the one-time download |
| **Flutter template in exports** | BSD-3-Clause | exported projects contain only generated code plus the template |
| **Privacy** | | everything runs on the device; no sketch leaves it unless the user shares an export or a study zip; LAN mode sends the *element list* (not the drawing or photo) to the user's own laptop |

## What to do next, in order

1. **Decide the default layout engine on real sketches.** On synthetic data the LLM with the rules as fallback beats rules alone (+0.04 tree similarity for Gemma 4 E4B) but costs ~48 s per spec on a T4; measure quality on real sketches and latency on the device, and export Gemma (GGUF, `.litertlm`) if it goes into the demo.
2. **Run the Photo study and Collect mode** with classmates: the single biggest gain in credibility, and it re-measures the noise rates that the LLM training data assumes.
3. **Re-train the layout LLM on real recognizer errors** (`sft_data --noise …real_train.json`), and run the ablation *noise on/off*.
4. **Fine-tune the recognizer on real sketches** (`train --init`) and report with/without.
5. **On-device latency and memory** on the target tablet; verify the `.litertlm` export's parity with the Hugging Face model (the known fidelity risk).
6. **Improve the weakest photo pieces:** arrows (train on cut-shaft examples), ruled-paper photos in training, tiny marks.
7. **Stretch goals from the plan:** **GRPO** (reinforcement learning with a reward made of schema validity, tree similarity and box IoU), an **icon vocabulary** in the legend, **styling attributes** in the spec, an **iOS** build.

:::viva Viva
**What are the main limitations?** Generic icons, no styling, English handwriting only, a synthetic-to-real gap that the pending studies measure, photo arrows, and that the on-device LLM needs a modern device.

**What are your contributions?** (1) A stroke-level transformer recognizer with pairwise grouping and average-linkage clustering; (2) a compact closed-vocabulary UI spec, with a fine-tuned small LLM and a rules twin; (3) a fully offline Android pipeline with fallbacks at every stage; (4) a programmatic dataset (RICO → specs → human-like sketches and photos) and protocols for collecting real labelled sketches; (5) a photo mode built from a deterministic vectorizer and a recognizer fine-tuned on its output.

**What would you do with another month?** The Photo and Collect studies, then GRPO for the layout model and an icon vocabulary.
:::

:::remember Remember
- Say the limits first: **generic icons, no styling, English only, synthetic data, photo arrows, heavy on-device LLM**.
- Biggest evidence gap: **real sketches and photos**. Second: **LLM latency on a device**.
- RICO: **never committed**; Apache-2.0 models; Hershey acknowledgement; everything on-device.
- Next: **Photo/Collect studies → decide the default engine → real-error retraining → on-device latency**.
:::
