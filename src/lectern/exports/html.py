"""lesson.html Export: single-file study page (player + clickable bilingual transcript + chapters + glossary)."""

from __future__ import annotations

import html
import json
import os
from dataclasses import asdict
from importlib import resources
from pathlib import Path

from ..glossary import GlossaryView
from ..layout import display_target
from ..model import Content
from .notes import lesson_terms


def write_html(content: Content, view: GlossaryView, path: Path, lesson_dir: Path, course: str | None) -> None:
    m = content.media
    first_time = {}
    for s in content.sentences:
        for t in view.find(s.source):
            first_time.setdefault(t.key, s.start)
    data = {
        "title": m.title, "url": m.url, "channel": m.channel, "duration": m.duration, "course": course,
        "theme": content.theme,
        "video": os.path.relpath(lesson_dir / m.video_file, path.parent),
        "chapters": [asdict(c) for c in content.chapters],
        "sentences": [{
            "id": s.id, "start": round(s.start, 2), "end": round(s.end, 2), "source": s.source, "target": s.target,
            "flags": s.flags, "source_original": s.source_original, "correction_note": s.correction_note,
            "segments": [{"start": round(g.start, 2), "end": round(g.end, 2), "source": g.source, "target": display_target(g.target)}
                         for g in s.segments],
        } for s in content.sentences],
        "terms": [{"source": t.source, "target": t.target, "keep_source": t.keep_source, "status": t.status,
                   "explanation": t.explanation, "first": first_time.get(t.key)}
                  for t in lesson_terms(content, view)],
    }
    template = resources.files("lectern.assets").joinpath("lesson.html").read_text(encoding="utf-8")
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    page = template.replace("__TITLE__", html.escape(m.title)).replace("__DATA__", payload)
    path.write_text(page, encoding="utf-8")
