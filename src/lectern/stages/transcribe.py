"""transcribe: timed words → Sentences. Human captions are preferred over speech recognition."""

from __future__ import annotations

import time

from .. import asr, media
from ..model import FLAG_LOW_CONFIDENCE
from ..pipeline import Ctx
from ..segmentation import cues_to_words, words_to_sentences

LOW_PROB = 0.5


def run(ctx: Ctx) -> None:
    lesson, m = ctx.lesson, ctx.c.media
    if m.captions_file and ctx.cfg.asr.prefer_human_captions:
        cues = media.parse_vtt(lesson.path(m.captions_file))
        words = cues_to_words(cues)
        m.transcript_source = "captions"
        ctx.log(f"Using human captions ({len(cues)} cues)")
    else:
        model = ctx.cfg.asr.model
        ctx.log(f"Recognising speech with {model} (first run downloads the model) …")
        t = time.time()
        words = asr.transcribe(lesson.path(m.audio_file), model, language=ctx.c.source_language[:2].lower())
        m.transcript_source = f"asr:{model}"
        ctx.log(f"{len(words)} words in {time.time() - t:.0f}s")

    sentences = words_to_sentences(words)
    for s in sentences:
        if any(w.prob is not None and w.prob < LOW_PROB for w in s.words):
            s.flag(FLAG_LOW_CONFIDENCE)
    ctx.c.sentences = sentences
    ctx.c.chapters = []
    ctx.log(f"{len(sentences)} sentences")
