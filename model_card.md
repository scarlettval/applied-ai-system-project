# Model Card: PawPal+ Care Guidelines Advisor

## System overview

- **What it does:** checks a PawPal+ daily pet-care plan against retrieved care guidelines and reports gaps (missing task, task skipped for lack of time, under a minimum), each with a confidence score and a source citation. An explanation is written by Gemini from the retrieved guideline text only, with a deterministic template as fallback.
- **Components:** keyword + IDF retriever (`retriever.py`), rule-based advisor (`advisor.py`), Gemini explainer with template fallback (`explain.py`, model `gemini-3.5-flash-lite` by default).
- **Intended use:** a reminder tool for pet owners planning a day of routine care. It suggests; the owner decides.
- **Not intended for:** medical or veterinary decisions, dosing, diagnosing, or any species other than dogs and cats.

## Data

- `knowledge/dog_care.md` and `knowledge/cat_care.md`: paraphrased from the ASPCA General Dog Care and General Cat Care pages.
- `knowledge/medication.md`: general advice with no source URL; findings from it are labeled "unsourced".
- No personal data is stored. Gemini receives only species, task categories, minutes and guideline text (pets are sent as PET1, PET2, ...).

## Evaluation results

- 46 of 46 automated tests pass (18 original + 28 new; Gemini mocked).
- `eval_advisor.py`: 5 of 5 scenarios pass; 5 warnings, average confidence 0.88 (min 0.41, max 1.00); two runs identical.

## Limitations and biases

_TODO (Scarlett): answer in your own words. What are the limitations or biases in your system?_

## Misuse and safeguards

_TODO (Scarlett): Could your AI be misused, and how would you prevent that?_

## What surprised me while testing

_TODO (Scarlett): What surprised you while testing your AI's reliability?_

## AI collaboration

_TODO (Scarlett): How did you use AI during this project (prompting, debugging, design)?_

### A suggestion I accepted

_TODO (Scarlett): which suggestion, and why you kept it._

### A suggestion I rejected or revised

_TODO (Scarlett): which suggestion, what you changed, and why (over-engineered, out of scope, wrong, poor fit...)._

## Future improvements

_TODO (Scarlett): what you would add next._

<!--
Notes from the build session you can draw on (delete this comment before submitting):
- An earlier AI helper wrote SPEC.md for ~2 hours of work with 8 stages; you cut it to fit 1 hour
  (Streamlit display and evidence/ outputs dropped or reduced).
- The first knowledge-base draft from Claude had "30 min of walking per day", "15 min of play for cats" and
  "adult cats eat two meals a day". You checked the ASPCA pages and none of those numbers were there,
  so the content was rewritten from the sources and the minute rules were removed.
- You removed the outdated medication source link and chose to keep medication.md unsourced; the system
  labels it and scores it lower instead of hiding it.
- Reused your Module 3 DocuBot retrieval approach (tokenizing, stemming, match threshold) for retriever.py.
- A test caught a bug: a rabbit was reported as "checked" because the general "species: any" meds rule
  matched the search even though the rabbit had no meds.
- Gemini in real runs: hedged high-confidence findings, omitted that a walk was skipped for time, and
  repeated one guideline as several bullets. The output check only verifies that a source is cited.
- The confidence score depends mostly on word overlap, so a rule can score 1.00 just because the words
  match; it measures retrieval match, not how correct the advice is.
-->
