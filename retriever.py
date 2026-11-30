"""Retriever: loads pet-care guidelines from knowledge/*.md and finds the ones relevant to a query.

Each knowledge file looks like this:

    Source: https://example.org/page      (optional; files without it are "unsourced")

    ## Dog daily exercise
    species: dog                          (required: dog, cat, any, ...)
    category: walk                        (optional; must match a PawPal+ task category to be checked)
    min_minutes_per_day: 30               (optional; enables the "under the minimum" check)
    required: always                      (optional: always | if_scheduled)
    severity: high                        (optional: high | medium | low)

    Plain-language guidance text...

Scoring is keyword based (adapted from my Module 3 DocuBot): query words are
compared with each section's words, and rarer words count more (IDF weighting).
strength = weight of matched query words / weight of all query words, so it is
already between 0 and 1: 1.0 means every query word was found in the section.
"""

from __future__ import annotations

import logging
import math
import re
from dataclasses import dataclass, field
from pathlib import Path

logger = logging.getLogger(__name__)

STOPWORDS = {
    "a", "an", "the", "is", "are", "be", "to", "of", "in", "on", "for", "and",
    "or", "it", "do", "does", "how", "what", "with", "my", "this", "that", "all",
}
KNOWN_FIELDS = {"species", "category", "min_minutes_per_day", "required", "severity"}
REQUIRED_VALUES = {"always", "if_scheduled"}
DEFAULT_MIN_SCORE = 0.3


def stem(word: str) -> str:
    """Strip a few endings so related forms match (walking -> walk, feeding -> feed)."""
    for suffix in ("ing", "ed"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            return word[: -len(suffix)]
    return word


def tokenize(text: str) -> list[str]:
    """Lowercase, split into words, drop stopwords, and stem."""
    return [stem(w) for w in re.findall(r"[a-z0-9_]+", text.lower()) if w not in STOPWORDS]


@dataclass
class Chunk:
    """One guideline section from a knowledge file."""

    title: str
    text: str
    source: str                      # file name, e.g. "dog_care.md"
    source_url: str | None           # None when the file has no Source: line
    fields: dict = field(default_factory=dict)

    @property
    def species(self) -> str:
        return self.fields.get("species", "")

    @property
    def category(self) -> str | None:
        return self.fields.get("category")

    @property
    def is_rule(self) -> bool:
        """A section is a checkable rule if it names a category and when it is required."""
        return bool(self.category) and self.fields.get("required") in REQUIRED_VALUES


def parse_file(path: Path) -> list[Chunk]:
    """Split one knowledge file into Chunks. Bad sections are logged and skipped, never raised."""
    text = path.read_text(encoding="utf8")
    source_match = re.search(r"^Source:\s*(\S+)", text, flags=re.MULTILINE)
    source_url = source_match.group(1) if source_match else None
    if source_url is None:
        logger.warning("%s has no Source: line; its guidelines will be marked unsourced", path.name)

    chunks = []
    # Everything before the first "## " is the file header; each later piece is one section.
    for section in re.split(r"^## ", text, flags=re.MULTILINE)[1:]:
        title, _, body = section.partition("\n")
        fields, guidance = {}, []
        for line in body.splitlines():
            key, sep, value = line.partition(":")
            key = key.strip().lower()
            if sep and key in KNOWN_FIELDS and not guidance:
                fields[key] = value.strip().lower()
            elif line.strip() or guidance:
                guidance.append(line)
        guidance_text = " ".join(" ".join(guidance).split())

        if not fields.get("species") or not guidance_text:
            logger.warning("Skipping section %r in %s: missing species or guidance text", title.strip(), path.name)
            continue
        if "min_minutes_per_day" in fields:
            try:
                fields["min_minutes_per_day"] = int(fields["min_minutes_per_day"])
            except ValueError:
                logger.warning("Ignoring bad min_minutes_per_day %r in %s", fields["min_minutes_per_day"], path.name)
                del fields["min_minutes_per_day"]
        if "required" in fields and fields["required"] not in REQUIRED_VALUES:
            logger.warning("Ignoring bad required value %r in %s", fields["required"], path.name)
            del fields["required"]

        chunks.append(Chunk(title.strip(), guidance_text, path.name, source_url, fields))
    return chunks


class Retriever:
    """Keyword search over the guideline sections in a knowledge folder."""

    def __init__(self, folder: str | Path = "knowledge") -> None:
        """Load every .md file in folder. A missing or empty folder gives an empty index, not an error."""
        folder = Path(folder)
        self.chunks: list[Chunk] = []
        if not folder.is_dir():
            logger.warning("Knowledge folder %s not found; advisor will not be able to check plans", folder)
        else:
            for path in sorted(folder.glob("*.md")):
                self.chunks.extend(parse_file(path))
        if not self.chunks:
            logger.warning("No guidelines loaded from %s", folder)

        # Each chunk is searchable by its title, guidance text, species and category.
        self._tokens = [
            set(tokenize(f"{c.title} {c.text} {c.species} {c.category or ''}")) for c in self.chunks
        ]
        n = len(self.chunks)
        doc_freq: dict[str, int] = {}
        for tokens in self._tokens:
            for t in tokens:
                doc_freq[t] = doc_freq.get(t, 0) + 1
        # A word missing from every chunk gets the highest weight, so unknown words
        # (e.g. "rabbit") pull the strength down instead of being ignored.
        self._idf = lambda t: math.log((n + 1) / (doc_freq.get(t, 0) + 1)) + 1
        logger.info("Loaded %d guideline sections from %s", n, folder)

    def rule_categories(self) -> set[str]:
        """Every task category that some guideline has a rule for."""
        return {c.category for c in self.chunks if c.is_rule}

    def search(self, query: str, k: int = 3, min_score: float = DEFAULT_MIN_SCORE) -> list[tuple[float, Chunk]]:
        """Return up to k (strength, chunk) pairs, best first, with strength >= min_score.

        Never raises: an empty query, empty index or no match all return [].
        """
        query_terms = set(tokenize(query))
        if not query_terms or not self.chunks:
            logger.warning("Search %r skipped: %s", query, "empty query" if not query_terms else "no guidelines loaded")
            return []

        total = sum(self._idf(t) for t in query_terms)
        hits = []
        for chunk, tokens in zip(self.chunks, self._tokens):
            strength = sum(self._idf(t) for t in query_terms & tokens) / total
            if strength >= min_score:
                hits.append((round(strength, 3), chunk))
        hits.sort(key=lambda h: -h[0])
        hits = hits[:k]

        top = hits[0][0] if hits else 0.0
        logger.info("Search %r -> %d hits (top strength %.2f)", query, len(hits), top)
        if not hits:
            logger.warning("No guideline matched %r", query)
        return hits
