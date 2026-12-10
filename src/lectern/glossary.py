"""Glossary: global + Course levels, candidate vs confirmed Terms."""

from __future__ import annotations

import re
from pathlib import Path

import yaml

from .model import CANDIDATE, CONFIRMED, Term

HEADER = """\
# Lectern Glossary.
# Edit freely. Set `status: confirmed` on Terms you have checked: confirmed Terms are never
# overwritten by re-running a Stage. `keep_source: true` renders the source form (e.g. mmap)
# instead of a translation. `aliases` are other spellings or likely mis-hearings.
"""


class Glossary:
    def __init__(self, path: Path | None, terms: list[Term] | None = None):
        self.path = path
        self.terms: dict[str, Term] = {}
        for t in terms or []:
            self.terms[t.key] = t

    # ---------- IO ----------
    @classmethod
    def load(cls, path: Path) -> "Glossary":
        if not path.exists():
            return cls(path)
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        return cls(path, [Term.from_dict(d) for d in data.get("terms", []) if d and d.get("source")])

    def save(self) -> None:
        assert self.path is not None
        self.path.parent.mkdir(parents=True, exist_ok=True)
        ordered = sorted(self.terms.values(), key=lambda t: (t.status != CONFIRMED, t.key))
        body = yaml.safe_dump({"terms": [t.to_dict() for t in ordered]},
                              allow_unicode=True, sort_keys=False, width=100)
        self.path.write_text(HEADER + body, encoding="utf-8")

    # ---------- editing ----------
    def add_candidate(self, term: Term) -> str:
        """Add or refresh a candidate. Returns 'added' | 'updated' | 'kept' | 'conflict'."""
        term.status = CANDIDATE
        existing = self.terms.get(term.key)
        if existing is None:
            self.terms[term.key] = term
            return "added"
        if existing.status == CONFIRMED:
            if term.target and term.target != existing.target and not existing.keep_source:
                # never change a confirmed Term; just remember the disagreement for the learner
                note = f"proposed: {term.target}"
                if note not in existing.conflict:
                    existing.conflict = (existing.conflict + "; " + note).strip("; ")
                return "conflict"
            return "kept"
        # candidate vs candidate: keep the earlier one but record disagreement
        if term.target and existing.target and term.target != existing.target and not existing.keep_source:
            note = f"also proposed: {term.target}"
            if note not in existing.conflict:
                existing.conflict = (existing.conflict + "; " + note).strip("; ")
            return "conflict"
        existing.explanation = existing.explanation or term.explanation
        existing.aliases = sorted(set(existing.aliases) | set(term.aliases))
        existing.first_seen = existing.first_seen or term.first_seen
        return "updated"

    def __len__(self) -> int:
        return len(self.terms)


class GlossaryView:
    """Read-only merge of global and Course Glossaries (Course wins, confirmed wins)."""

    def __init__(self, *layers: Glossary):
        merged: dict[str, Term] = {}
        for layer in layers:  # later layers override earlier ones
            for key, term in layer.terms.items():
                old = merged.get(key)
                if old is None or term.status == CONFIRMED or old.status != CONFIRMED:
                    merged[key] = term
        self.terms = merged
        self._patterns = {
            key: re.compile(
                r"(?<![\w-])(" + "|".join(re.escape(f) for f in sorted({t.source, *t.aliases}, key=len, reverse=True)) + r")(?![\w-])",
                re.IGNORECASE,
            )
            for key, t in merged.items() if t.source.strip()
        }

    def find(self, text: str) -> list[Term]:
        """Terms whose source form or an alias occurs in text (word-boundary match)."""
        return [self.terms[k] for k, p in self._patterns.items() if p.search(text)]

    def prompt_block(self, text: str | None = None, limit: int = 60) -> str:
        terms = self.find(text) if text is not None else list(self.terms.values())
        terms = sorted(terms, key=lambda t: t.status != CONFIRMED)[:limit]
        lines = []
        for t in terms:
            render = f'keep "{t.source}" in English' if t.keep_source else f'"{t.target}"'
            extra = f" ({t.explanation})" if t.explanation else ""
            lines.append(f"- {t.source} → {render}{extra}")
        return "\n".join(lines)

    def mismatches(self, source: str, target: str) -> list[Term]:
        """Confirmed Terms present in source but whose agreed rendering is missing from target."""
        bad = []
        for t in self.find(source):
            if t.status != CONFIRMED:
                continue
            render = t.rendering
            if render and render.lower() not in target.lower():
                bad.append(t)
        return bad

    def __len__(self) -> int:
        return len(self.terms)
