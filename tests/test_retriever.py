"""Tests for the guideline Retriever, using the small fixture knowledge base (not the real one)."""

from pathlib import Path

from retriever import Retriever

FIXTURES = Path(__file__).parent / "fixtures" / "knowledge"


def test_loads_sections_and_fields():
    retriever = Retriever(FIXTURES)
    titles = {c.title for c in retriever.chunks}
    assert {"Dog exercise", "Dog feeding", "Medication on schedule", "Cat play"} <= titles
    walk = next(c for c in retriever.chunks if c.title == "Dog exercise")
    assert walk.species == "dog"
    assert walk.category == "walk"
    assert walk.fields["min_minutes_per_day"] == 30
    assert walk.source == "dogs.md"
    assert walk.source_url == "https://example.org/test-dogs"


def test_file_without_source_line_is_unsourced():
    meds = next(c for c in Retriever(FIXTURES).chunks if c.category == "meds")
    assert meds.source_url is None


def test_skips_section_without_species():
    titles = {c.title for c in Retriever(FIXTURES).chunks}
    assert "Broken section with no species" not in titles


def test_bad_minutes_value_is_dropped_but_section_kept():
    grooming = next(c for c in Retriever(FIXTURES).chunks if c.title == "Bad minutes value")
    assert "min_minutes_per_day" not in grooming.fields


def test_dog_walk_query_finds_dog_exercise_first():
    hits = Retriever(FIXTURES).search("dog walk")
    assert hits[0][1].title == "Dog exercise"
    assert hits[0][0] == 1.0


def test_strength_is_between_0_and_1():
    for strength, _ in Retriever(FIXTURES).search("dog walking feeding", k=10, min_score=0.0):
        assert 0.0 <= strength <= 1.0


def test_nonsense_query_returns_empty_list():
    assert Retriever(FIXTURES).search("xylophone quantum") == []


def test_empty_query_returns_empty_list():
    assert Retriever(FIXTURES).search("   ") == []


def test_missing_folder_gives_empty_results(tmp_path):
    retriever = Retriever(tmp_path / "does_not_exist")
    assert retriever.chunks == []
    assert retriever.search("dog walk") == []


def test_rule_categories():
    assert Retriever(FIXTURES).rule_categories() == {"walk", "feeding", "meds", "enrichment", "grooming"}
