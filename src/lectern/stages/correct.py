"""correct: fix speech-recognition mis-hearings (Glossary-aware), keeping before/after."""

from __future__ import annotations

import difflib

from .. import prompts
from ..layout import retime_words
from ..model import FLAG_CORRECTED
from ..pipeline import Ctx
from ..slides import slide_block
from ..util import batched, numbered, parallel_map

BATCH = 30
MIN_SIMILARITY = 0.6


def run(ctx: Ctx) -> None:
    c, lesson = ctx.c, ctx.lesson
    # start from the recognised text on re-runs
    for s in c.sentences:
        if s.source_original is not None:
            s.source = s.source_original
            s.words = retime_words(s.words, s.source)
            s.source_original, s.correction_note = None, ""
            s.unflag(FLAG_CORRECTED)

    if c.media.transcript_source == "captions":
        ctx.log("Human captions: no correction needed")
        return

    view = lesson.glossary_view()
    by_id = {s.id: s for s in c.sentences}

    def work(batch):
        text = " ".join(s.source for s in batch)
        system = prompts.CORRECT_SYSTEM.format(
            source_language=c.source_language, title=c.media.title, theme=c.theme,
            glossary=view.prompt_block(text) or "(none)")

        def validate(obj):
            if not isinstance(obj.get("fixes"), list):
                raise ValueError('missing "fixes" list')

        user = numbered(batch) + slide_block(c.slides, batch[0].start, batch[-1].end,
                                             "Text on the slides shown during these sentences (correctly spelled; use it "
                                             "to fix mis-heard words, never to add content)")
        return ctx.llm.chat_json(system, user, validate=validate, temperature=0.0)["fixes"]

    results = parallel_map(work, batched(c.sentences, BATCH), workers=ctx.cfg.llm.concurrency,
                           desc="Correcting", console=ctx.console)
    applied = rejected = 0
    for fixes in results:
        for f in fixes:
            s = by_id.get(f.get("id"))
            new = str(f.get("text", "")).strip()
            if s is None or not new or new == s.source:
                continue
            if _only_case_of_ordinary_words(s.source, new):
                continue
            if difflib.SequenceMatcher(None, s.source.lower(), new.lower()).ratio() < MIN_SIMILARITY:
                rejected += 1     # too different: a rewrite, not a recognition fix
                continue
            s.source_original = s.source
            s.correction_note = str(f.get("note", ""))[:200]
            s.source = new
            s.words = retime_words(s.words, new)
            s.flag(FLAG_CORRECTED)
            applied += 1
    ctx.log(f"{applied} sentences corrected" + (f", {rejected} over-eager rewrites rejected" if rejected else ""))


def _only_case_of_ordinary_words(old: str, new: str) -> bool:
    """True if the fix only re-capitalises ordinary words (e.g. "And" → "and"): noise, not a recognition error.
    Single letters and non-alphabetic tokens are identifiers (f → F) and count as real fixes."""
    a, b = old.split(), new.split()
    if len(a) != len(b) or old.lower() != new.lower():
        return False
    return all(x == y or (len(x) > 2 and x.isalpha()) for x, y in zip(a, b))
