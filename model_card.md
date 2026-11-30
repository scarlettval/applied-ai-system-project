# Model Card: PawPal+ Care Guidelines Advisor

## System overview

- **What it does:** checks a PawPal+ daily pet-care plan against retrieved care guidelines and reports gaps (missing task, task skipped for lack of time, under a minimum), each with a confidence score and a source citation. An explanation is written by Gemini from the retrieved guideline text only, with a deterministic template as fallback.
- **Components:** keyword + IDF retriever (`retriever.py`), rule-based advisor (`advisor.py`), Gemini explainer with template fallback (`explain.py`, model `gemini-3.5-flash-lite` by default). Used by both the Streamlit app (`app.py`) and the CLI (`main.py`).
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

- **Only dogs and cats are covered.** The knowledge base has no guidelines for bunnies or any other species. For a bunny, the advisor says "No care guidelines found; this plan was not checked" instead of guessing, and Gemini is never called. That is the safe answer, but owners of other pets get no help at all. The one exception is meds: the general `species: any` medication rule still applies, so a bunny with a meds task is checked for meds and nothing else.
- **The knowledge comes from one source.** The dog and cat guidelines are paraphrased from two ASPCA "general care" pages. They describe a typical adult pet, so the system is biased toward that pet: it ignores age (puppies need more meals), breed, health conditions and the pet's own vet instructions.
- **It checks presence, not quality or amount.** The ASPCA pages don't give daily minute numbers, so a 5-minute walk counts as a walk. The "under the minimum" check exists and is tested, but it never fires on the real data.
- **Exact words matter.** Retrieval and rule matching are keyword based. A dog task typed with the category `exercise` instead of `walk` would not count, and the advisor would wrongly say "no walk planned".
- **Confidence is not correctness.** The score measures how well a guideline's words match the query, times a species factor. A rule can score 1.00 just because the words line up; it says nothing about whether the advice is right for this pet.
- **`medication.md` is unsourced.** I kept it because what it says is reasonable and tells owners to follow their vet. The system labels it "unsourced" and scores it lower instead of hiding that.
- **Gemini's explanation is only partly checked.** The output check confirms that a source file is cited, not that every sentence is faithful to the guideline.
- **The evaluation is small and self-written:** 5 scenarios, and I wrote both the scenarios and the expected answers.

## Misuse and safeguards

The main risk is someone treating the advisor as veterinary advice, for example trusting "the plan meets every guideline" as proof their pet is fine, or changing medication timing because of a suggestion. A second risk is the knowledge base itself: anyone who can edit `knowledge/*.md` can change what the system tells owners, including adding false or unsourced advice.

Safeguards in the system:

- **Suggest only.** The advisor is read-only; it never adds, removes or moves a task, and a test proves the plan is identical before and after review. The app and CLI say the owner decides.
- **Show the evidence.** Every finding shows its confidence and source file, and the Streamlit app shows the guideline text and URL, so the owner can judge it. Unsourced guidelines are labeled.
- **Keep Gemini on a leash.** Gemini only sees the retrieved guideline text and is told not to add facts, numbers or medical advice. An answer that cites no guideline file is thrown away and the template is used instead.
- **Privacy.** Gemini never receives the owner's name, pet names or task titles; pets are sent as PET1, PET2.
- **Refuse when unsure.** Unknown species get "not checked" instead of borrowed dog or cat rules.
- **Bad knowledge files fail safely.** Sections without a species or with bad values are logged and skipped.

What I would add to prevent misuse further: a visible "not veterinary advice" notice in the app, and a review step (or at least a required `Source:` line) before new guidelines are accepted into the knowledge base.

## What surprised me while testing

- **Gemini was the least reliable part, even with strict instructions.** In real runs it hedged findings the advisor was fully confident about ("may be worth checking"), left out that Rex's walk was _skipped for lack of time_, and turned one medication guideline into three repeated bullets. Everything it said came from the guideline, but the wording changed the meaning. That is why the app shows the advisor's own findings first and Gemini's text only as the explanation.
- **A test caught a bug I would not have noticed from the output.** A bunny with only a feeding task was reported as "checked" because the general meds rule (`species: any`) matched the search, even though the bunny had no meds. Nothing was actually compared with its plan. Now a pet only counts as checked when a guideline really applies to it.
- **The first knowledge-base draft sounded right but wasn't backed by the source.** It said dogs need at least 30 minutes of walking, cats need 15 minutes of play, and adult cats eat two meals a day. When I read the ASPCA pages, none of those numbers were there (ASPCA even says one meal a day is usually enough for adult dogs). Advice that sounds plausible still has to be checked.
- **The rule checks were boringly reliable.** They matched every expected finding in all 5 scenarios, and two full evaluation runs were identical.

## AI collaboration

I used AI as a collaborator through the whole project: another AI helper wrote a `SPEC.md` and a first architecture diagram just to get an idea of what could be done (files currently discarted since they are different than what is now present), and I built the system with Claude.

- **Planning:** I had a lot of ideas for extending PawPal+, and the spec was written for about 2 hours of work. I asked Claude to map the rubric to concrete deliverables and cut the plan down to an MVP I could build in about an hour, then build it one step at a time so I could review and commit after each part.
- **Design:** Claude proposed the structure (knowledge files with rule fields, retriever, read-only advisor, confidence formula, Gemini explanation with a template fallback) and reused the keyword retrieval approach from my Module 3 DocuBot.
- **Content:** Claude couldn't open the ASPCA pages, so I gave it their text, and it rewrote the guidelines to match only what the pages say.
- **Testing and debugging:** Claude wrote the tests and the evaluation script, ran them, and fixed the bunny bug the tests found. It also checked the Streamlit changes by running the app headlessly.
- **Documentation:** Claude drafted the README, the diagram and this model card from what we built and observed; I reviewed them and wrote my reflection.

### A suggestion I accepted

**Simplify to an MVP, with deterministic checks and the LLM only for wording.** Instead of letting Gemini decide what is wrong with a plan, the code decides (missing / skipped / under the minimum) and Gemini only explains the findings, using only the retrieved guideline text. I kept this because it makes the results testable and repeatable (the evaluation runs without an API key), and the app still works when Gemini is down or there is no key. Seeing Gemini hedge and drop details in real runs confirmed it was the right call. I also agreed with the suggestion to base the knowledge on a legitimate source (ASPCA) and to cite the source file in every finding.

### A suggestion I rejected or revised

**The guideline content.** Claude's first draft of the knowledge base included specific numbers (30 minutes of walking a day for dogs, 15 minutes of play for cats, two meals a day for adult cats) with ASPCA links, but it could not open those links, so it was guessing. I opened them, gave Claude the actual page text, and had it rewrite both files to say only what ASPCA says. The minute rules were removed, and a litter-box rule was added because the cat page gives a clear daily rule. I rejected the first version because invented numbers don't belong in a system whose whole point is trustworthy, cited advice. For the medication file, the suggested source page had been taken down, so I removed the link. I kept the text because it tells owners to follow their vet, and the system labels it "unsourced".

**Keeping the advisor in the terminal only.** To save time, Claude suggested leaving the Streamlit app unchanged and showing the advisor only in the CLI. I accepted that for the MVP, but a real user never sees the terminal, so once the core worked I had it added to the Streamlit app (findings, confidence, sources, guideline text and the explanation). I also asked for a way to edit and delete tasks in the app.

## Future improvements

- Guidelines for more species (bunnies first), each from a real source.
- A sourced medication guideline, and a rule that new knowledge files must have a `Source:` line.
- Category synonyms (`exercise` = `walk`) so wording doesn't cause false warnings.
- Age-aware rules, since the ASPCA feeding advice differs for puppies.
- A stronger check on Gemini's answer: confirm every sentence is supported by the guideline, not just that a source is cited.
- A larger evaluation set, ideally with scenarios and expected answers written by someone other than me.
- Saving pets and tasks between sessions in the Streamlit app.
