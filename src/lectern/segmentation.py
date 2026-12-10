"""Turn timed words into Sentences. Pure functions, unit-tested."""

from __future__ import annotations

import re

from .model import Sentence, Word

ABBREVIATIONS = {
    "e.g.", "i.e.", "etc.", "vs.", "mr.", "mrs.", "ms.", "dr.", "prof.", "fig.", "approx.",
    "no.", "inc.", "ltd.", "st.", "u.s.", "a.k.a.",
}
END_RE = re.compile(r"[.?!][\"')\]]*$")
SOFT_BREAK_RE = re.compile(r"[,;:][\"')\]]*$")
CONNECTORS = {"and", "but", "so", "because", "which", "where", "when", "then", "or", "while", "although"}

MAX_WORDS = 45          # longer Sentences are split at the best soft break
LONG_PAUSE = 1.5        # seconds; a pause this long after enough words ends a Sentence
MIN_WORDS_FOR_PAUSE = 6


def _ends_sentence(word: str) -> bool:
    w = word.strip()
    if not END_RE.search(w):
        return False
    if w.lower() in ABBREVIATIONS:
        return False
    if re.fullmatch(r"(?:[A-Za-z]\.){2,}", w):  # acronyms like "U.S." / "I.O."
        return False
    return True


def join_words(words: list[Word]) -> str:
    text = " ".join(w.text.strip() for w in words if w.text.strip())
    return re.sub(r"\s+([,.;:?!%)\]])", r"\1", text)


def _best_split(words: list[Word]) -> int:
    """Index after which to split an over-long run of words."""
    n = len(words)
    mid = n / 2
    best, best_score = n // 2, float("inf")
    for i in range(5, n - 5):
        w = words[i].text.strip()
        nxt = words[i + 1].text.strip().lower().strip(",.")
        gap = words[i + 1].start - words[i].end
        score = abs(i + 1 - mid)
        if SOFT_BREAK_RE.search(w):
            score -= n * 0.3
        elif nxt in CONNECTORS:
            score -= n * 0.15
        score -= min(gap, 1.0) * n * 0.2
        if score < best_score:
            best, best_score = i, score
    return best + 1


def _cap(words: list[Word], max_words: int) -> list[list[Word]]:
    if len(words) <= max_words:
        return [words]
    k = _best_split(words)
    return _cap(words[:k], max_words) + _cap(words[k:], max_words)


def words_to_sentences(words: list[Word], max_words: int = MAX_WORDS) -> list[Sentence]:
    groups: list[list[Word]] = []
    cur: list[Word] = []
    for i, w in enumerate(words):
        if not w.text.strip():
            continue
        cur.append(w)
        nxt = words[i + 1] if i + 1 < len(words) else None
        pause = (nxt.start - w.end) if nxt else 0.0
        if _ends_sentence(w.text) or (pause >= LONG_PAUSE and len(cur) >= MIN_WORDS_FOR_PAUSE):
            groups.append(cur)
            cur = []
    if cur:
        groups.append(cur)

    # glue tiny fragments ("Okay." "Right.") to the following sentence when close in time
    merged: list[list[Word]] = []
    for g in groups:
        if merged and len(merged[-1]) <= 2 and g[0].start - merged[-1][-1].end < 1.0:
            merged[-1] = merged[-1] + g
        else:
            merged.append(g)

    sentences: list[Sentence] = []
    for g in merged:
        for part in _cap(g, max_words):
            sentences.append(Sentence(
                id=len(sentences), start=part[0].start, end=part[-1].end,
                source=join_words(part), words=part,
            ))
    return sentences


def cues_to_words(cues: list[tuple[float, float, str]]) -> list[Word]:
    """Approximate word timings for caption cues (no word timestamps): spread by character length."""
    words: list[Word] = []
    for start, end, text in cues:
        toks = text.split()
        if not toks:
            continue
        total = sum(len(t) + 1 for t in toks)
        t = start
        for tok in toks:
            dur = (end - start) * (len(tok) + 1) / total
            words.append(Word(tok, t, t + dur, None))
            t += dur
    return words
