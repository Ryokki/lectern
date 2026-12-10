"""Screen layout of Segments: how many screens, splitting, timing from words. Pure functions."""

from __future__ import annotations

import difflib
import math
import re

from .model import Segment, Sentence, Word

# Limits for one bilingual screen (Chinese line on top, English below).
MAX_TARGET_CHARS = 26       # one line of Chinese at the built-in style
MAX_SOURCE_CHARS = 90       # about two lines of English
MAX_TARGET_CPS = 9.0        # Chinese characters per second (Netflix zh-Hans adult limit)
MIN_SEGMENT_SECONDS = 0.8

ZH_BREAKS = "，。；：？！、,;:?!"


def display_len(text: str) -> int:
    """Length that counts CJK as 1 and ASCII words roughly by characters/2."""
    cjk = len(re.findall(r"[　-〿一-鿿＀-￯]", text))
    other = len(re.sub(r"[　-〿一-鿿＀-￯\s]", "", text))
    return cjk + math.ceil(other / 2)


def screens_needed(source: str, target: str) -> int:
    return max(1, math.ceil(display_len(target) / MAX_TARGET_CHARS), math.ceil(len(source) / MAX_SOURCE_CHARS))


def tokens(text: str) -> list[str]:
    return text.split()


def _norm(s: str) -> str:
    return re.sub(r"[\s，。；：？！、,.;:?!\"'“”‘’]", "", s)


def pieces_valid(sentence: Sentence, source_pieces: list[str], target_pieces: list[str], n: int) -> bool:
    if len(source_pieces) != n or len(target_pieces) != n:
        return False
    if any(not p.strip() for p in source_pieces) or any(not p.strip() for p in target_pieces):
        return False
    if [t for p in source_pieces for t in tokens(p)] != tokens(sentence.source):
        return False
    ratio = difflib.SequenceMatcher(None, _norm("".join(target_pieces)), _norm(sentence.target)).ratio()
    return ratio >= 0.9


def pieces_fit(target_pieces: list[str]) -> bool:
    return all(display_len(p) <= MAX_TARGET_CHARS * 1.3 for p in target_pieces)


def segments_from_pieces(sentence: Sentence, source_pieces: list[str], target_pieces: list[str]) -> list[Segment]:
    """Time each piece from the Sentence's words (pieces cut at token boundaries)."""
    words = sentence.words
    toks = tokens(sentence.source)
    # words and source tokens normally align 1:1; if not (e.g. after correction), scale by position
    segs: list[Segment] = []
    idx = 0
    for src, tgt in zip(source_pieces, target_pieces):
        k = len(tokens(src))
        a, b = idx, idx + k - 1
        if words and len(words) == len(toks):
            start, end = words[a].start, words[b].end
        else:
            span = sentence.end - sentence.start
            start = sentence.start + span * a / len(toks)
            end = sentence.start + span * (b + 1) / len(toks)
        segs.append(Segment(start=start, end=end, source=src.strip(), target=tgt.strip()))
        idx += k
    # close small gaps inside a Sentence so text doesn't flicker
    for x, y in zip(segs, segs[1:]):
        if 0 < y.start - x.end < 0.5:
            x.end = y.start
    segs[0].start, segs[-1].end = sentence.start, sentence.end
    return segs


def fallback_split(sentence: Sentence, n: int) -> tuple[list[str], list[str]]:
    """Deterministic split when the LLM fails: source at soft breaks, target proportionally at punctuation."""
    toks = tokens(sentence.source)
    n = min(n, len(toks))
    cuts = []
    for i in range(1, n):
        ideal = round(len(toks) * i / n)
        best, best_score = ideal, float("inf")
        for j in range(max(1, ideal - 4), min(len(toks) - 1, ideal + 4) + 1):
            score = abs(j - ideal) - (2 if re.search(r"[,;:]$", toks[j - 1]) else 0)
            if score < best_score and (not cuts or j > cuts[-1]):
                best, best_score = j, score
        cuts.append(best)
    bounds = [0, *cuts, len(toks)]
    src = [" ".join(toks[a:b]) for a, b in zip(bounds, bounds[1:])]

    tgt_text = sentence.target
    tcuts = []
    for i in range(1, n):
        ratio = sum(len(s) for s in src[:i]) / max(1, len(sentence.source))
        ideal = round(len(tgt_text) * ratio)
        candidates = [m.end() for m in re.finditer(f"[{ZH_BREAKS}]", tgt_text)]
        cand = min(candidates, key=lambda c: abs(c - ideal), default=ideal)
        if abs(cand - ideal) > max(4, len(tgt_text) // (2 * n)):
            cand = ideal
        if tcuts and cand <= tcuts[-1]:
            cand = min(len(tgt_text) - 1, tcuts[-1] + 1)
        tcuts.append(cand)
    tb = [0, *tcuts, len(tgt_text)]
    tgt = [tgt_text[a:b] for a, b in zip(tb, tb[1:])]
    return src, tgt


def single_segment(sentence: Sentence) -> list[Segment]:
    return [Segment(sentence.start, sentence.end, sentence.source, sentence.target)]


def target_cps(seg: Segment) -> float:
    return display_len(seg.target) / max(MIN_SEGMENT_SECONDS, seg.end - seg.start)


_CUT_AFTER = set("，、；：。？！,;:?! ")
MAX_LINGER = 1.5  # seconds a subtitle may stay into the following silence


def rebalance_target(segs: list[Segment]) -> list[Segment]:
    """Re-cut the translation across a Sentence's Segments to follow speech durations.

    Chinese word order often differs from English, so a meaning-paired split can put a long Chinese piece on a short
    stretch of speech. If the Sentence as a whole is readable, move the cuts (only at punctuation) so each screen's
    share of characters matches its share of time. Correspondence is approximate anyway (ADR 0002)."""
    if len(segs) < 2 or max(target_cps(g) for g in segs) <= MAX_TARGET_CPS:
        return segs
    text = "".join(g.target for g in segs)
    total_t = sum(max(g.end - g.start, 0.01) for g in segs)
    if display_len(text) / total_t > MAX_TARGET_CPS:
        return segs
    cuts_ok = [i + 1 for i, ch in enumerate(text[:-1]) if ch in _CUT_AFTER]
    cuts, prev, acc = [], 0, 0.0
    for g in segs[:-1]:
        acc += max(g.end - g.start, 0.01)
        want = len(text) * acc / total_t
        options = [c for c in cuts_ok if c > prev]
        if not options:
            return segs
        best = min(options, key=lambda c: abs(c - want))
        cuts.append(best)
        prev = best
    pieces = [text[a:b] for a, b in zip([0] + cuts, cuts + [len(text)])]
    if any(not p.strip() for p in pieces):
        return segs
    new = [Segment(g.start, g.end, g.source, p.strip()) for g, p in zip(segs, pieces)]
    return new if max(target_cps(g) for g in new) < max(target_cps(g) for g in segs) else segs


def linger(segs: list[Segment]) -> None:
    """Let fast screens stay into the following silence (in time order, never overlapping the next screen)."""
    for g, nxt in zip(segs, segs[1:] + [None]):
        if target_cps(g) <= MAX_TARGET_CPS:
            continue
        need = g.start + display_len(g.target) / MAX_TARGET_CPS
        limit = min(g.end + MAX_LINGER, nxt.start if nxt else g.end + MAX_LINGER)
        g.end = max(g.end, min(need, limit))


def display_target(text: str) -> str:
    """Subtitle convention for Chinese: no trailing full stop, inner commas/full stops become spaces."""
    text = text.strip()
    text = re.sub(r"[。，]$", "", text)
    text = re.sub(r"[，。](?=\S)", "  ", text)
    return text


def retime_words(words: list[Word], new_text: str) -> list[Word]:
    """Re-attach timings after the Source text was corrected (token-level diff)."""
    new_toks = tokens(new_text)
    old_toks = [w.text for w in words]
    if not words:
        return []
    out: list[Word] = []
    sm = difflib.SequenceMatcher(None, [t.lower() for t in old_toks], [t.lower() for t in new_toks], autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for i, j in zip(range(i1, i2), range(j1, j2)):
                w = words[i]
                out.append(Word(new_toks[j], w.start, w.end, w.prob))
        elif j2 > j1:
            if i2 > i1:
                start, end = words[i1].start, words[i2 - 1].end
            else:  # pure insertion: squeeze next to neighbour
                ref = words[min(i1, len(words) - 1)]
                start = end = ref.start if i1 < len(words) else ref.end
            step = (end - start) / (j2 - j1)
            for k, j in enumerate(range(j1, j2)):
                out.append(Word(new_toks[j], start + k * step, start + (k + 1) * step, None))
    return out
