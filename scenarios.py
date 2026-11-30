"""Fixed example households used by the CLI demo (main.py) and the evaluation (eval_advisor.py).

Each scenario has a builder that returns a fresh Owner, a description, and the
findings we expect the advisor to report as (pet, category, kind) tuples.
"""

from __future__ import annotations

from pawpal_system import Owner, Pet, Task


def jordan_demo() -> Owner:
    """The original PawPal+ demo: a dog and a cat, 90 minutes. The cat has no feeding or litter task."""
    owner = Owner("Jordan", available_minutes=90, preferences=["walk"])
    mochi = Pet("Mochi", "dog", age=3)
    luna = Pet("Luna", "cat", age=5)
    owner.add_pet(mochi)
    owner.add_pet(luna)
    # Added out of time order on purpose, to show sort_by_time() working.
    luna.add_task(Task("Play with wand toy", 20, "medium", "enrichment", preferred_time="17:30"))
    mochi.add_task(Task("Brush coat", 15, "low", "grooming", frequency="weekly"))
    luna.add_task(Task("Give meds", 5, "high", "meds", preferred_time="09:00"))
    mochi.add_task(Task("Breakfast", 10, "high", "feeding", preferred_time="09:00"))  # same time as meds
    mochi.add_task(Task("Morning walk", 30, "high", "walk", preferred_time="08:00"))
    mochi.add_task(Task("Long hike", 60, "low", "walk", frequency="once"))
    return owner


def busy_morning() -> Owner:
    """Only 20 minutes: the dog's walk and the cat's meds do not fit."""
    owner = Owner("Sam", available_minutes=20)
    rex = Pet("Rex", "dog", age=4)
    kiki = Pet("Kiki", "cat", age=2)
    owner.add_pet(rex)
    owner.add_pet(kiki)
    rex.add_task(Task("Breakfast", 10, "high", "feeding"))
    rex.add_task(Task("Walk", 30, "medium", "walk"))
    kiki.add_task(Task("Dinner", 5, "high", "feeding"))
    kiki.add_task(Task("Scoop litter", 5, "high", "litter"))
    kiki.add_task(Task("Thyroid pill", 5, "low", "meds"))
    return owner


def all_good() -> Owner:
    """Everything the guidelines ask for fits in the day: the advisor should stay quiet."""
    owner = Owner("Alex", available_minutes=120)
    bo = Pet("Bo", "dog", age=6)
    mia = Pet("Mia", "cat", age=1)
    owner.add_pet(bo)
    owner.add_pet(mia)
    bo.add_task(Task("Breakfast", 10, "high", "feeding"))
    bo.add_task(Task("Park walk", 40, "high", "walk"))
    mia.add_task(Task("Breakfast", 5, "high", "feeding"))
    mia.add_task(Task("Scoop litter", 5, "medium", "litter"))
    mia.add_task(Task("Brush", 10, "low", "grooming"))
    return owner


def unknown_species() -> Owner:
    """A rabbit: there are no rabbit guidelines, so the advisor must say it did not check."""
    owner = Owner("Riley", available_minutes=60)
    clover = Pet("Clover", "rabbit", age=2)
    owner.add_pet(clover)
    clover.add_task(Task("Fresh hay", 5, "high", "feeding"))
    clover.add_task(Task("Run time", 30, "medium", "enrichment"))
    return owner


def dog_without_walk() -> Owner:
    """The owner never added a walk task at all (not skipped, just missing)."""
    owner = Owner("Casey", available_minutes=60)
    pip = Pet("Pip", "dog", age=8)
    owner.add_pet(pip)
    pip.add_task(Task("Dinner", 10, "high", "feeding"))
    pip.add_task(Task("Brush teeth", 5, "medium", "grooming"))
    return owner


SCENARIOS = {
    "jordan_demo": (jordan_demo, "Original PawPal+ demo (dog + cat, 90 min)",
                    {("Luna", "feeding", "missing"), ("Luna", "litter", "missing")}),
    "busy_morning": (busy_morning, "Only 20 min: walk and meds do not fit",
                     {("Rex", "walk", "skipped"), ("Kiki", "meds", "skipped")}),
    "all_good": (all_good, "Plan meets every guideline",
                 set()),
    "unknown_species": (unknown_species, "Rabbit, no rabbit guidelines",
                        {("Clover", None, "no_guidelines")}),
    "dog_without_walk": (dog_without_walk, "Dog with no walk task at all",
                         {("Pip", "walk", "missing")}),
}
