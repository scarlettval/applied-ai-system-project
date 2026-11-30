"""Turns advisor findings into a short explanation for the owner.

Two paths:
- gemini:   Gemini writes the explanation from the retrieved guideline text ONLY.
- template: a fixed, deterministic explanation built from the same findings.

The template is used when there is no GEMINI_API_KEY, when the call fails or
times out, or when Gemini's answer fails the output check (it must cite at least
one of the guideline files it was given). The app works fully without a key.

Privacy guardrail: Gemini never sees the owner's name, pet names or task titles,
only species, categories, minutes and guideline text. Pets are sent as PET1,
PET2, ... and the names are put back into the answer afterwards.
"""

from __future__ import annotations

import logging
import os

from advisor import Finding

logger = logging.getLogger(__name__)

DEFAULT_MODEL = "gemini-3.5-flash-lite"
TIMEOUT_MS = 20_000

ISSUE_TEXT = {
    "skipped": "a {category} task was planned but skipped because the owner ran out of time",
    "missing": "no {category} task is in today's plan",
    "under_minimum": "{planned} min of {category} planned, guideline minimum is {minimum} min",
}


def template_explanation(findings: list[Finding]) -> str:
    """Deterministic explanation: each finding, its confidence, and the guideline it came from."""
    if not findings:
        return "Advisor: today's plan meets every care guideline that was found for your pets."
    lines = []
    for f in findings:
        if f.level == "info":
            lines.append(f"- {f.message}")
            continue
        lines.append(f"- {f.message} ({f.confidence_label} confidence, {f.confidence:.2f})")
        lines.append(f'  Guideline [{f.citation()}]: "{f.guideline_text}"')
    lines.append("These are suggestions; you decide whether to change the plan.")
    return "\n".join(lines)


def build_prompt(findings: list[Finding], aliases: dict[str, str]) -> str:
    """Prompt with only anonymized facts and the retrieved guideline text."""
    facts = []
    for f in findings:
        if f.level != "warning":
            continue
        issue = ISSUE_TEXT[f.kind].format(
            category=f.category, planned=f.rule.get("planned_minutes"), minimum=f.rule.get("min_minutes_per_day"))
        facts.append(
            f"- {aliases[f.pet]} ({f.species}): {issue}. Confidence: {f.confidence_label}.\n"
            f'  Guideline from {f.source}: "{f.guideline_text}"'
        )
    return (
        "You help a pet owner review today's pet-care plan.\n"
        "Rules:\n"
        "- Use ONLY the guideline text below. Do not add facts, numbers or medical advice that are not in it.\n"
        "- Cite the source file name in square brackets, e.g. [dog_care.md], after each point.\n"
        "- Refer to pets exactly as written (PET1, PET2, ...).\n"
        "- For low-confidence items, say they may be worth checking rather than stating them as problems.\n"
        "- These are suggestions: the owner decides. Write at most 5 short bullet points.\n\n"
        "Findings:\n" + "\n".join(facts)
    )


def _gemini_client():
    """Create a Gemini client, or return None (with the reason logged) if no key is set."""
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass
    key = os.getenv("GEMINI_API_KEY")
    if not key:
        logger.info("Explanation: template (no GEMINI_API_KEY set)")
        return None
    from google import genai
    from google.genai import types
    return genai.Client(api_key=key, http_options=types.HttpOptions(timeout=TIMEOUT_MS))


def explain(findings: list[Finding], use_gemini: bool = True, client=None) -> tuple[str, str]:
    """Return (explanation_text, path) where path is "gemini" or "template"."""
    warnings = [f for f in findings if f.level == "warning"]
    if not use_gemini or not warnings:
        logger.info("Explanation: template (%s)", "Gemini turned off" if not use_gemini else "no warnings to explain")
        return template_explanation(findings), "template"

    try:
        client = client or _gemini_client()
        if client is None:
            return template_explanation(findings), "template"

        aliases = {pet: f"PET{i}" for i, pet in enumerate(dict.fromkeys(f.pet for f in findings), start=1)}
        model = os.getenv("GEMINI_MODEL", DEFAULT_MODEL)
        response = client.models.generate_content(model=model, contents=build_prompt(findings, aliases))
        text = (response.text or "").strip()

        # Output guardrail: the answer must cite at least one guideline file it was given.
        sources = {f.source for f in warnings}
        if not text or not any(src in text for src in sources):
            logger.warning("Explanation: template (Gemini answer was empty or cited no source)")
            return template_explanation(findings), "template"

        # Longest alias first so PET10 is not partly replaced by PET1.
        for pet, alias in sorted(aliases.items(), key=lambda kv: -len(kv[1])):
            text = text.replace(alias, pet)
        info = [f"- {f.message}" for f in findings if f.level == "info"]
        logger.info("Explanation: gemini (model %s)", model)
        return "\n".join([text, *info]), "gemini"
    except Exception as exc:  # any network, auth, quota or timeout error
        # Log only the error type and message, never the key.
        logger.warning("Explanation: template (Gemini call failed: %s: %s)", type(exc).__name__, exc)
        return template_explanation(findings), "template"
