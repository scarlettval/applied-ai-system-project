"""Tests for the explanation step. Gemini is always mocked: these tests make no network calls."""

from types import SimpleNamespace

import explain as explain_module
from advisor import Finding
from explain import explain

WALK = Finding(
    pet="Rex", species="dog", category="walk", level="warning", kind="missing",
    message="No walk task is planned for Rex today.", guideline_text="Dogs need daily exercise.",
    source="dog_care.md", source_url="https://example.org", confidence=1.0, confidence_label="high",
    rule={"min_minutes_per_day": None, "planned_minutes": 0, "severity": "high"},
)


class FakeClient:
    """Stands in for genai.Client; records the prompt and returns a canned answer or raises."""

    def __init__(self, answer=None, error=None):
        self.prompt, self.answer, self.error = None, answer, error
        self.models = self

    def generate_content(self, model, contents):
        self.prompt = contents
        if self.error:
            raise self.error
        return SimpleNamespace(text=self.answer)


def test_template_path_when_no_key(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr(explain_module, "load_dotenv", lambda: None, raising=False)
    monkeypatch.setattr("dotenv.load_dotenv", lambda: None)
    text, path = explain([WALK])
    assert path == "template"
    assert "Dogs need daily exercise." in text
    assert "[dog_care.md]" in text


def test_gemini_answer_is_used_and_names_restored():
    client = FakeClient(answer="- PET1 has no walk today [dog_care.md].")
    text, path = explain([WALK], client=client)
    assert path == "gemini"
    assert text == "- Rex has no walk today [dog_care.md]."


def test_prompt_contains_guideline_but_no_pet_name():
    client = FakeClient(answer="- PET1 needs a walk [dog_care.md].")
    explain([WALK], client=client)
    assert "Dogs need daily exercise." in client.prompt
    assert "Rex" not in client.prompt


def test_gemini_error_falls_back_to_template():
    text, path = explain([WALK], client=FakeClient(error=TimeoutError("too slow")))
    assert path == "template"
    assert "Dogs need daily exercise." in text


def test_answer_without_citation_falls_back_to_template():
    text, path = explain([WALK], client=FakeClient(answer="Your dog is fine, no worries."))
    assert path == "template"


def test_no_warnings_skips_gemini():
    client = FakeClient(answer="should not be used")
    text, path = explain([], client=client)
    assert path == "template"
    assert client.prompt is None
