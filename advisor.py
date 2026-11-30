"""PlanAdvisor: checks a PawPal+ plan against retrieved care guidelines and reports gaps.

The advisor only suggests. It never adds, removes, reorders or edits tasks; the
owner decides what to do with each finding.

Confidence formula
------------------
    confidence = retrieval_strength * species_match

- retrieval_strength (0..1) comes from Retriever.search: how much of the query
  "<species> <category>" the guideline matched.
- species_match is 1.0 when the guideline is written for the pet's species and
  0.7 when it is a general "species: any" guideline (less specific to this pet).

Labels: >= 0.6 "high", >= 0.3 "moderate", below that "low". Low-confidence
findings are worded as soft suggestions, never as facts.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

from pawpal_system import Pet, Scheduler, Task
from retriever import Chunk, Retriever

logger = logging.getLogger(__name__)

SPECIES_MATCH = {"exact": 1.0, "any": 0.7}


def confidence_label(confidence: float) -> str:
    """Turn a 0..1 confidence into high / moderate / low."""
    if confidence >= 0.6:
        return "high"
    if confidence >= 0.3:
        return "moderate"
    return "low"


@dataclass
class Finding:
    """One thing the advisor noticed about one pet's plan."""

    pet: str
    species: str
    category: str | None
    level: str                       # "warning" or "info"
    kind: str                        # "skipped", "missing", "under_minimum" or "no_guidelines"
    message: str
    guideline_text: str = ""
    source: str = ""                 # knowledge file name
    source_url: str | None = None    # None means the guideline is unsourced
    confidence: float = 0.0
    confidence_label: str = "low"
    rule: dict = field(default_factory=dict)

    def citation(self) -> str:
        """Short source tag for display, e.g. "dog_care.md" or "medication.md (unsourced)"."""
        if not self.source:
            return "no source"
        return self.source if self.source_url else f"{self.source} (unsourced)"


class PlanAdvisor:
    """Retrieves guidelines for each pet and compares them with the generated plan."""

    def __init__(self, retriever: Retriever) -> None:
        self.retriever = retriever

    def review(self, scheduler: Scheduler, plan: list[Task]) -> list[Finding]:
        """Return findings for every pet in the scheduler's owner. Read-only: plan and tasks are not changed."""
        planned_ids = {id(t) for t in plan}
        todays = scheduler.get_todays_tasks()
        skipped = [t for t in todays if id(t) not in planned_ids]
        # Tasks already done today still count toward the guideline.
        done_today = [
            t for t in scheduler.owner.get_all_tasks() if t.completed and t.due_date == scheduler.today
        ]

        findings = []
        for pet in scheduler.owner.pets:
            pet_plan = [t for t in plan + done_today if t.pet_name == pet.name]
            pet_skipped = [t for t in skipped if t.pet_name == pet.name]
            findings.extend(self._review_pet(pet, pet_plan, pet_skipped))

        for f in findings:
            logger.info("Finding for %s [%s/%s, conf %.2f]: %s", f.pet, f.level, f.category, f.confidence, f.message)
        return findings

    def _review_pet(self, pet: Pet, pet_plan: list[Task], pet_skipped: list[Task]) -> list[Finding]:
        species = pet.species.strip().lower()
        # Check every category the pet has a task in, plus every category some rule
        # says is needed (so a dog with no walk task at all is still checked for walks).
        categories = {t.category for t in pet_plan + pet_skipped} | self.retriever.rule_categories()

        findings, checked_any = [], False
        for category in sorted(categories):
            hit = self._best_rule(species, category)
            if hit is None:
                continue
            strength, chunk = hit
            # Only count the pet as "checked" if this guideline actually applies to it: an
            # if_scheduled "any species" rule (meds) says nothing about a rabbit without meds.
            has_task = any(t.category == category for t in pet_plan + pet_skipped)
            if chunk.fields.get("required") == "always" or has_task:
                checked_any = True
            finding = self._check_rule(pet, species, category, chunk, strength, pet_plan, pet_skipped)
            if finding:
                findings.append(finding)

        if not checked_any:
            logger.warning("No guidelines found for %s (%s); plan not checked", pet.name, species)
            findings.append(Finding(
                pet=pet.name, species=species, category=None, level="info", kind="no_guidelines",
                message=f"No care guidelines found for {pet.name} ({species}); this plan was not checked.",
            ))
        return findings

    def _best_rule(self, species: str, category: str) -> tuple[float, Chunk] | None:
        """Search for "<species> <category>" and keep the best hit that is a rule for this species and category."""
        for strength, chunk in self.retriever.search(f"{species} {category}", k=5):
            if chunk.is_rule and chunk.category == category and chunk.species in (species, "any"):
                return strength, chunk
        return None

    def _check_rule(self, pet, species, category, chunk, strength, pet_plan, pet_skipped) -> Finding | None:
        """Compare one guideline with the plan. Returns a Finding, or None if the plan meets it."""
        planned = [t for t in pet_plan if t.category == category]
        skipped = [t for t in pet_skipped if t.category == category]
        planned_minutes = sum(t.duration_minutes for t in planned)
        min_minutes = chunk.fields.get("min_minutes_per_day")

        if chunk.fields.get("required") == "if_scheduled" and not planned and not skipped:
            return None  # e.g. meds: only checked for pets that actually have meds

        if not planned and skipped:
            kind = "skipped"
            titles = ", ".join(t.title for t in skipped)
            message = f"{pet.name}'s {category} task ({titles}) was skipped because there was not enough time today."
        elif not planned:
            kind = "missing"
            message = f"No {category} task is planned for {pet.name} today."
        elif min_minutes and planned_minutes < min_minutes:
            kind = "under_minimum"
            message = (f"{pet.name} has {planned_minutes} min of {category} planned; "
                       f"the guideline suggests at least {min_minutes} min.")
        else:
            return None  # plan meets the guideline: no noise

        match = SPECIES_MATCH["exact"] if chunk.species == species else SPECIES_MATCH["any"]
        confidence = round(strength * match, 2)
        label = confidence_label(confidence)
        if label == "low":
            message = f"Possibly worth checking: {message[0].lower()}{message[1:]}"

        return Finding(
            pet=pet.name, species=species, category=category, level="warning", kind=kind, message=message,
            guideline_text=chunk.text, source=chunk.source, source_url=chunk.source_url,
            confidence=confidence, confidence_label=label,
            rule={"min_minutes_per_day": min_minutes, "planned_minutes": planned_minutes,
                  "severity": chunk.fields.get("severity", "medium")},
        )
