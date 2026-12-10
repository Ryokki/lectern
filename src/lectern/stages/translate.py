"""translate: ① draft whole Sentences → ② review/rewrite → ③ split into Segments → ④ checks. See ADR 0002.

Progress survives crashes through the LLM cache: re-running repeats no finished call.
"""

from __future__ import annotations

import re

from .. import layout, prompts
from ..model import (FLAG_REWRITTEN, FLAG_TERM_MISMATCH, FLAG_TOO_FAST, FLAG_TOO_LONG, Sentence)
from ..pipeline import Ctx
from ..util import batched, parallel_map

BATCH = 12
SPLIT_BATCH = 10
CONTEXT_BEFORE = 3
CONTEXT_AFTER = 2


_NO_CHANGE = re.compile(r"no change|unchanged|keep as is|无需修改|不需要修改|保持不变", re.I)


def _with_context(all_s: list[Sentence], batch: list[Sentence], body: str) -> str:
    first, last = batch[0].id, batch[-1].id
    before = [s for s in all_s if first - CONTEXT_BEFORE <= s.id < first]
    after = [s for s in all_s if last < s.id <= last + CONTEXT_AFTER]
    parts = []
    if before:
        parts.append("Context before (do not translate):\n" + "\n".join(s.source for s in before))
    parts.append(body)
    if after:
        parts.append("Context after (do not translate):\n" + "\n".join(s.source for s in after))
    return "\n\n".join(parts)


def _ids_validator(key: str, ids: set[int]):
    def validate(obj):
        items = obj.get(key)
        if not isinstance(items, list):
            raise ValueError(f'missing "{key}" list')
        got = {i.get("id") for i in items if str(i.get("text", "")).strip()}
        missing = ids - got
        if missing:
            raise ValueError(f"missing or empty translations for ids {sorted(missing)}")
    return validate


def run(ctx: Ctx) -> None:
    c, lesson = ctx.c, ctx.lesson
    sents = c.sentences
    view = lesson.glossary_view()
    fmt = dict(source_language=c.source_language, target_language=c.target_language,
               title=c.media.title, theme=c.theme, style=prompts.STYLE_GUIDE)
    workers = ctx.cfg.llm.concurrency
    for s in sents:
        for f in (FLAG_REWRITTEN, FLAG_TERM_MISMATCH, FLAG_TOO_FAST, FLAG_TOO_LONG):
            s.unflag(f)
        s.target_draft, s.review_note = None, ""

    # ① draft
    def draft(batch):
        text = " ".join(s.source for s in batch)
        system = prompts.TRANSLATE_SYSTEM.format(**fmt, glossary=view.prompt_block(text) or "(none)")
        body = "Translate:\n" + "\n".join(f"[{s.id}] {s.source}" for s in batch)
        obj = ctx.llm.chat_json(system, _with_context(sents, batch, body),
                                validate=_ids_validator("translations", {s.id for s in batch}))
        return {int(t["id"]): str(t["text"]).strip() for t in obj["translations"]}

    for result in parallel_map(draft, batched(sents, BATCH), workers=workers, desc="① Translating",
                               console=ctx.console):
        for s in sents:
            if s.id in result:
                s.target = result[s.id]

    # ② review / rewrite
    review_model = ctx.cfg.llm.review_model or None

    def review(batch):
        text = " ".join(s.source for s in batch)
        system = prompts.REVIEW_SYSTEM.format(**fmt, glossary=view.prompt_block(text) or "(none)")
        body = "Review:\n" + "\n".join(f"[{s.id}] SOURCE: {s.source}\n     DRAFT: {s.target}" for s in batch)

        def validate(obj):
            if not isinstance(obj.get("revisions"), list):
                raise ValueError('missing "revisions" list')
        return ctx.llm.chat_json(system, _with_context(sents, batch, body), model=review_model,
                                 thinking=ctx.cfg.llm.review_thinking if review_model else None,
                                 validate=validate, temperature=0.2)["revisions"]

    by_id = {s.id: s for s in sents}
    rewritten = {"accuracy": 0, "readability": 0}
    for revisions in parallel_map(review, batched(sents, BATCH), workers=workers, desc="② Reviewing",
                                  console=ctx.console):
        for r in revisions:
            s = by_id.get(r.get("id"))
            new = str(r.get("text", "")).strip()
            reason = str(r.get("reason", ""))
            if s is None or not new or new == s.target or _NO_CHANGE.search(reason):
                continue
            if any(t.target in s.target and t.target not in new for t in view.find(s.source) if not t.keep_source):
                continue      # a revision must not drop a glossary rendering the draft had
            s.target_draft, s.target = s.target, new
            kind = str(r.get("kind", "readability"))
            s.review_note = f"{kind}: {reason}"[:300]
            s.flag(FLAG_REWRITTEN)
            rewritten[kind if kind in rewritten else "readability"] += 1
    ctx.log(f"Review rewrote {rewritten['accuracy']} for accuracy, {rewritten['readability']} for readability")

    # term consistency: confirmed Terms must be rendered as agreed
    bad = [s for s in sents if view.mismatches(s.source, s.target)]
    if bad:
        def fix(batch):
            body = "\n".join(
                f"[{s.id}] SOURCE: {s.source}\n     TRANSLATION: {s.target}\n     REQUIRED: "
                + "; ".join(f'"{t.source}" → "{t.rendering}"' for t in view.mismatches(s.source, s.target))
                for s in batch)
            obj = ctx.llm.chat_json(prompts.FIX_TERMS_SYSTEM.format(**fmt), body,
                                    validate=_ids_validator("translations", {s.id for s in batch}))
            return {int(t["id"]): str(t["text"]).strip() for t in obj["translations"]}
        for result in parallel_map(fix, batched(bad, BATCH), workers=workers, desc="Fixing terms",
                                   console=ctx.console):
            for i, text in result.items():
                by_id[i].target = text
        for s in bad:
            if view.mismatches(s.source, s.target):
                s.flag(FLAG_TERM_MISMATCH)

    # ③ split into Segments
    need = [(s, layout.screens_needed(s.source, s.target)) for s in sents]
    for s, n in need:
        if n == 1:
            s.segments = layout.single_segment(s)
    multi = [(s, n) for s, n in need if n > 1]
    for s, _ in multi:
        s.segments = []

    def split(batch):
        body = "\n\n".join(f"[{s.id}] N={n}\nENGLISH: {s.source}\nTRANSLATION: {s.target}" for s, n in batch)
        system = prompts.SPLIT_SYSTEM.format(**fmt)
        expected = {s.id: (s, n) for s, n in batch}

        def validate(obj):
            items = obj.get("items")
            if not isinstance(items, list):
                raise ValueError('missing "items" list')
            bad_ids = []
            for it in items:
                pair = expected.get(it.get("id"))
                if pair and not layout.pieces_valid(pair[0], it.get("source") or [], it.get("target") or [], pair[1]):
                    bad_ids.append(it.get("id"))
            if bad_ids:
                raise ValueError(f"items {bad_ids} violate the rules (English pieces must join to the exact "
                                 f"original; exactly N pieces each; translation pieces must join to the translation)")
        try:
            obj = ctx.llm.chat_json(system, body, validate=validate, temperature=0.0)
            return {int(it["id"]): (it["source"], it["target"]) for it in obj["items"]}
        except Exception:
            return {}

    fallback = 0
    for result in parallel_map(split, batched(multi, SPLIT_BATCH), workers=workers, desc="③ Splitting screens",
                               console=ctx.console):
        for s, n in multi:
            if s.id in result and layout.pieces_fit(result[s.id][1]):
                s.segments = layout.segments_from_pieces(s, *result[s.id])
    for s, n in multi:
        if len(s.segments) != n or "".join(x.source for x in s.segments).replace(" ", "") != s.source.replace(" ", ""):
            src, tgt = layout.fallback_split(s, n)
            s.segments = layout.segments_from_pieces(s, src, tgt)
            fallback += 1
    if fallback:
        ctx.log(f"[yellow]{fallback} sentences split by the deterministic fallback[/]")

    # ④ readability fixes, then checks
    for s in sents:
        s.segments = layout.rebalance_target(s.segments)
    layout.linger([g for s in sents for g in s.segments])
    for s in sents:
        if any(layout.target_cps(seg) > layout.MAX_TARGET_CPS for seg in s.segments):
            s.flag(FLAG_TOO_FAST)
        if any(layout.display_len(seg.target) > layout.MAX_TARGET_CHARS * 1.3 for seg in s.segments):
            s.flag(FLAG_TOO_LONG)
    n_seg = sum(len(s.segments) for s in sents)
    ctx.log(f"{len(sents)} sentences → {n_seg} subtitle screens")
