"""Tests for PlanAdvisor, using the fixture knowledge base (dog walk rule: at least 30 min)."""

from dataclasses import astuple
from pathlib import Path

from advisor import PlanAdvisor, confidence_label
from pawpal_system import Owner, Pet, Scheduler, Task
from retriever import Retriever

FIXTURES = Path(__file__).parent / "fixtures" / "knowledge"


def run(pet: Pet, minutes: int = 120):
    """Build an owner with one pet, generate the plan, and return (plan, findings)."""
    owner = Owner("Test", available_minutes=minutes)
    owner.add_pet(pet)
    scheduler = Scheduler(owner)
    plan = scheduler.generate_plan()
    return plan, PlanAdvisor(Retriever(FIXTURES)).review(scheduler, plan)


def by_category(findings):
    return {f.category: f for f in findings}


def test_dog_with_no_walk_gets_missing_walk_finding():
    dog = Pet("Rex", "dog", tasks=[Task("Breakfast", 10, "high", "feeding")])
    findings = by_category(run(dog)[1])
    assert "walk" in findings
    assert "No walk task" in findings["walk"].message
    assert findings["walk"].source == "dogs.md"


def test_short_walk_is_under_minimum():
    dog = Pet("Rex", "dog", tasks=[Task("Breakfast", 10, "high", "feeding"), Task("Quick walk", 10, "high", "walk")])
    walk = by_category(run(dog)[1])["walk"]
    assert walk.rule == {"min_minutes_per_day": 30, "planned_minutes": 10, "severity": "high"}
    assert "at least 30 min" in walk.message


def test_meds_skipped_for_time_says_skipped():
    dog = Pet("Rex", "dog", tasks=[
        Task("Breakfast", 10, "high", "feeding"),
        Task("Walk", 30, "high", "walk"),
        Task("Pill", 5, "low", "meds"),
    ])
    meds = by_category(run(dog, minutes=40)[1])["meds"]
    assert "skipped because there was not enough time" in meds.message
    assert meds.source_url is None  # general.md has no Source: line
    assert meds.citation() == "general.md (unsourced)"


def test_compliant_plan_has_no_findings():
    dog = Pet("Rex", "dog", tasks=[Task("Breakfast", 10, "high", "feeding"), Task("Walk", 30, "high", "walk")])
    assert run(dog)[1] == []


def test_meds_not_required_for_pet_without_meds():
    dog = Pet("Rex", "dog", tasks=[Task("Breakfast", 10, "high", "feeding"), Task("Walk", 30, "high", "walk")])
    assert "meds" not in by_category(run(dog)[1])


def test_unknown_species_gets_info_finding_with_zero_confidence():
    bunny = Pet("Clover", "rabbit", tasks=[Task("Hay", 5, "high", "feeding")])
    findings = run(bunny)[1]
    assert len(findings) == 1
    assert findings[0].level == "info"
    assert findings[0].confidence == 0.0
    assert "not checked" in findings[0].message


def test_exact_species_scores_higher_than_any():
    dog = Pet("Rex", "dog", tasks=[Task("Pill", 5, "low", "meds")])
    findings = by_category(run(dog, minutes=1)[1])
    assert findings["walk"].confidence > findings["meds"].confidence  # dog rule vs "species: any" rule


def test_confidence_labels():
    assert confidence_label(0.9) == "high"
    assert confidence_label(0.6) == "high"
    assert confidence_label(0.45) == "moderate"
    assert confidence_label(0.1) == "low"


def test_review_does_not_change_plan_or_tasks():
    dog = Pet("Rex", "dog", tasks=[Task("Breakfast", 10, "high", "feeding"), Task("Pill", 5, "low", "meds")])
    owner = Owner("Test", available_minutes=10)
    owner.add_pet(dog)
    scheduler = Scheduler(owner)
    plan = scheduler.generate_plan()
    before = ([id(t) for t in plan], [astuple(t) for t in dog.tasks])
    PlanAdvisor(Retriever(FIXTURES)).review(scheduler, plan)
    after = ([id(t) for t in plan], [astuple(t) for t in dog.tasks])
    assert before == after


def test_empty_knowledge_base_reports_not_checked(tmp_path):
    owner = Owner("Test")
    owner.add_pet(Pet("Rex", "dog", tasks=[Task("Walk", 30, "high", "walk")]))
    scheduler = Scheduler(owner)
    findings = PlanAdvisor(Retriever(tmp_path)).review(scheduler, scheduler.generate_plan())
    assert [f.level for f in findings] == ["info"]
