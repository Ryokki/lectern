"""terms: extract candidate Terms (with likely mis-hearings as aliases) into the Glossary, and the Lesson theme."""

from __future__ import annotations

from .. import prompts
from ..model import Term
from ..pipeline import Ctx, Paused
from ..slides import slide_block
from ..util import numbered, parallel_map

CHUNK_CHARS = 9000


def _chunks(sentences):
    chunk, size = [], 0
    for s in sentences:
        chunk.append(s)
        size += len(s.source) + 8
        if size >= CHUNK_CHARS:
            yield chunk
            chunk, size = [], 0
    if chunk:
        yield chunk


def run(ctx: Ctx) -> None:
    c, lesson = ctx.c, ctx.lesson
    view = lesson.glossary_view()
    known = "\n".join(f"- {t.source}" for t in view.terms.values()) or "(none)"
    system = prompts.TERMS_SYSTEM.format(source_language=c.source_language, target_language=c.target_language,
                                         known=known)
    header = f"Lecture title: {c.media.title}\nDescription: {c.media.description[:800]}\n\nTranscript:\n"
    ids = {s.id: s for s in c.sentences}

    def validate(obj):
        if not isinstance(obj.get("terms"), list):
            raise ValueError('missing "terms" list')

    def extract(chunk):
        user = header + numbered(chunk) + slide_block(c.slides, chunk[0].start, chunk[-1].end,
                                                      "Text on the slides shown meanwhile (correctly spelled)")
        return ctx.llm.chat_json(system, user, validate=validate)["terms"]

    results = parallel_map(extract, list(_chunks(c.sentences)), workers=ctx.cfg.llm.concurrency,
                           desc="Extracting terms", console=ctx.console)

    glossary = lesson.writable_glossary()
    counts: dict[str, int] = {}
    for terms in results:
        for d in terms:
            source = str(d.get("source", "")).strip()
            if not source:
                continue
            first = ids.get(d.get("first_id"))
            term = Term(
                source=source,
                target=str(d.get("target", "")).strip(),
                explanation=str(d.get("explanation", "")).strip(),
                keep_source=bool(d.get("keep_source", False)),
                aliases=[str(a).strip() for a in d.get("aliases") or [] if str(a).strip()
                         and str(a).strip().lower() != source.lower()],
                first_seen=f"{lesson.name}@{first.start:.0f}" if first else lesson.name,
            )
            outcome = glossary.add_candidate(term)
            counts[outcome] = counts.get(outcome, 0) + 1
    glossary.save()
    ctx.log(f"Glossary {glossary.path}: " + ", ".join(f"{v} {k}" for k, v in sorted(counts.items())))

    theme_sys = prompts.THEME_SYSTEM.format(source_language=c.source_language, target_language=c.target_language)
    opening = numbered(c.sentences[:120])
    c.theme = ctx.llm.chat_json(theme_sys, header + opening)["theme"]

    if ctx.review:
        lesson.mark_stage("terms", True)
        lesson.save()
        ctx.log(f"\n[bold yellow]Review the Glossary now:[/] {glossary.path}\n"
                "Fix translations, set `status: confirmed` on Terms you agree with, then re-run:\n"
                f"  lectern run {lesson.dir}")
        raise Paused()
