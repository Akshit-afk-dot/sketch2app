---
num:
part: Start here
title: How to use this guide
lead: This is not a summary. It is the whole project, explained from first principles, with every number traced to a script that produced it. Read it once, slowly, and you will be able to answer questions the examiners have not thought of yet.
---

## What this guide is, and is not

Sketch2App has a repository of roughly 18,000 lines of Python and Dart, ten design documents, and a stack of results files. Each of them answers a different question. `DESIGN.md` says *why*; `PROGRESS.md` says *when and what happened*; `docs/results.md` says *how well*; `docs/viva_notes.md` gives 37 short answers. None of them *teaches*. This guide does: it explains each idea from the ground up (what is a transformer, what is LoRA, what is tree edit distance), then shows exactly how that idea appears in this project, with the numbers, the thresholds, the file that implements it, and the alternative we rejected.

Three rules govern everything written here.

1. **Every number comes from the repository.** Results are from `docs/results.md` and the JSON files behind it; configuration values are from `ml/configs/*.yaml` and the source code; counts are from the data report. Where something has not been run yet it says **pending**, exactly as the project's own rule requires ("never estimate"). The few numbers with another source say so where they appear: the live Kaggle log of 2026-11-09, and worked examples whose arithmetic is shown. The few places where this guide explains a general idea (what LoRA is, how Otsu thresholding works) are general knowledge and are marked as such by being in the "Intuition" boxes.
2. **Status is as of 2026-11-09.** That includes the Gemma 4 E4B evaluation, which finished on Kaggle that morning and is scored here (chapters 11, 12 and 16).
3. **Honest beats impressive.** On their own, neither fine-tuned language model beats the rule-based layout builder by more than noise on synthetic data; only combined with the rules as a fallback, which is how the app runs it, does the language model pull clearly ahead. This guide says exactly that, with the intervals, because it is the question the examiners are most likely to press.

## How the book is organised

The pipeline is the table of contents. Follow one sketch from the pencil to the phone screen:

| Part | Chapters | The question it answers |
|---|---|---|
| A · Orientation | 1–2 | What is it, what models does it use, what do the stages pass to each other? |
| B · The contract | 3 | What exactly is a "UI spec" and why is it the centre of the design? |
| C · Getting strokes in | 4–6 | How do pen strokes, or a photo of paper, become data? How is handwriting read? |
| D · Recognizing elements | 7–8 | How do strokes become buttons, inputs and images? (the project's own model) |
| E · The data | 9 | Where does training data come from when nobody has labelled sketches? |
| F · Layout | 10–12 | How does a list of elements become an app? The rules, the fine-tuned LLM, and what happened on Kaggle. |
| G · Measuring | 13 | How do we know any of it works? Every metric, with worked examples. |
| H · Output | 14 | How does a spec become a live preview and an exported Flutter project? |
| I · The app | 15 | The Android app, the build system, and the engineering around the models. |
| J · Results and defence | 16–21 | Every result in one place, the bug museum, limitations, a 60-question viva drill, cheat sheets and an A–Z glossary. |

## The boxes

Each coloured box has one job, so you can skim a chapter by its boxes alone.

:::why Why this way
The reasoning behind a design choice, including the alternatives that were considered and rejected. These are the answers to "why did you…?"
:::

:::gotcha Gotcha
A subtle detail, edge case or trap: the kind of thing that works in a demo and fails in a viva if you have not noticed it.
:::

:::viva Viva
A question an examiner is likely to ask about this section, with the short answer.
:::

:::num Numbers
The measured values for this section, with where they came from.
:::

:::tip Intuition
A plain-language picture of an idea before the technical version.
:::

:::deep Deep dive
Extra detail you can skip on a first read.
:::

:::remember Remember
The few things to carry out of each chapter. If you only have time for one box per chapter, read this one.
:::

## Three ways to read it

- **30 minutes before a viva:** chapter 1 (pipeline and model table), chapter 16 (every result), chapter 19 (the drill), chapter 20 (the numbers sheet).
- **A focused evening:** add chapters 3, 8, 11 and 13: the spec, the recognizer, the language model and the metrics. These four carry most of the technical questions.
- **To be genuinely educated:** all of it, in order. Chapters build on each other; the glossary at the end (chapter 21) catches any term you have forgotten.

## The project in ten sentences

If you can say these ten sentences from memory and unpack any one of them, you understand the project.

1. Sketch2App turns a drawing of an app screen, made with a finger or stylus or on paper and photographed, into a live, tappable preview and an exported Flutter project, fully offline on an Android device.
2. Ink arrives as strokes of `(x, y, t)` points; a photo is converted into pseudo-strokes by a pure-Dart vectorizer, so everything downstream handles one kind of input.
3. Our own 2-million-parameter transformer classifies each stroke, groups strokes into elements by pairwise affinity plus average-linkage clustering, and decides each element's type; a copy fine-tuned on synthetic photos handles photos.
4. Google's ML Kit reads the handwriting: Digital Ink for pen strokes, text-recognition OCR for photos.
5. A layout stage turns the element list into a compact, closed-vocabulary JSON "UI spec", by default with hand-written rules, optionally with a fine-tuned small language model (Gemma 4 E4B, or Qwen3.5-0.8B).
6. The spec is validated against a JSON Schema plus semantic rules, so a bad model output is repaired, retried, or replaced by the rule-based result and never breaks the app.
7. A Dart interpreter renders the spec live; a deterministic code generator exports a Flutter project that passes `flutter analyze` with stricter-than-default lints.
8. There is no labelled sketch dataset, so training data is made programmatically: 66,261 real Android screens (RICO) become 42,313 specs, each is drawn as a noisy synthetic sketch with a known answer, and splits are by app so nothing leaks.
9. Every learned stage has a deterministic twin that is both the safety net in the demo and the baseline the learned model is measured against.
10. The headline results are honest: the learned recognizer beats rules by a wide margin (typed F1 0.980 against 0.487); the fine-tuned Gemma 4 E4B's raw output is level with the rules on synthetic data (tree similarity +0.017, within noise), but the language model with the rules as fallback, which is what the app runs, beats rules alone (+0.041, 95% interval +0.027 to +0.056); real-sketch studies are the remaining test.
