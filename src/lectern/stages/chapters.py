"""chapters: divide the Lesson into titled Chapters with learner-facing summaries."""

from __future__ import annotations

from .. import prompts
from ..model import Chapter
from ..pipeline import Ctx
from ..util import numbered


def run(ctx: Ctx) -> None:
    c = ctx.c
    sents = c.sentences
    if not sents:
        return
    ids = [s.id for s in sents]
    system = prompts.CHAPTERS_SYSTEM.format(source_language=c.source_language, target_language=c.target_language,
                                            title=c.media.title)

    def validate(obj):
        chs = obj.get("chapters")
        if not isinstance(chs, list) or not chs:
            raise ValueError('missing "chapters" list')
        firsts = [ch.get("first_id") for ch in chs]
        if any(f not in ids for f in firsts):
            raise ValueError("first_id must be an existing sentence id")
        if firsts != sorted(firsts) or len(set(firsts)) != len(firsts):
            raise ValueError("chapters must be in order with distinct first_id")

    obj = ctx.llm.chat_json(system, numbered(sents, with_time=True), validate=validate, temperature=0.2)
    if obj.get("theme"):
        c.theme = obj["theme"]
    chs = obj["chapters"]
    chs[0]["first_id"] = sents[0].id
    by_id = {s.id: s for s in sents}
    chapters = []
    for i, ch in enumerate(chs):
        first = ch["first_id"]
        last = chs[i + 1]["first_id"] - 1 if i + 1 < len(chs) else sents[-1].id
        chapters.append(Chapter(
            title=str(ch.get("title", "")), title_source=str(ch.get("title_source", "")),
            start=by_id[first].start, end=by_id[last].end, summary=str(ch.get("summary", "")),
            first_sentence=first, last_sentence=last,
        ))
    c.chapters = chapters
    ctx.log(f"{len(chapters)} chapters")
