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
from ..model import Content, Mark
from .notes import lesson_terms
from ..subtitle_styles import SubtitleStyle


def mark_view(m: Mark, content: Content) -> dict:
    """A Mark as the study page sees it: `i` is the index of its Sentence now (None if lost), `stale` if that
    Sentence's text has changed since the mark was made."""
    i, stale = m.place(content.sentences)
    return {**asdict(m), "i": i, "stale": stale}


def write_html(content: Content, view: GlossaryView, path: Path, lesson_dir: Path, course: str | None,
               style: SubtitleStyle | None = None, marks: list[Mark] | None = None) -> None:
    video = os.path.relpath(lesson_dir / content.media.video_file, path.parent)
    lesson_rel = os.path.relpath(lesson_dir, path.parent).replace(os.sep, "/")
    path.write_text(render_html(content, view, course, video, style=style, files=lesson_rel + "/",
                                marks=marks), encoding="utf-8")


def render_html(content: Content, view: GlossaryView, course: str | None, video: str, home: str = "",
                style: SubtitleStyle | None = None, styles: list[dict] | None = None, api: str = "",
                files: str = "", marks: list[Mark] | None = None) -> str:
    """The study page. `video` is the src for the player; `files` is the URL prefix of the Lesson directory
    (for slide images); `home` (optional) links back to the workbench;
    `styles` + `api` (workbench only) let the learner switch this Lesson's Subtitle Style from the page,
    and add or change `marks` (shown read-only without `api`)."""
    m = content.media
    first_time = {}
    for s in content.sentences:
        for t in view.find(s.source):
            first_time.setdefault(t.key, s.start)
    data = {
        "title": m.title, "url": m.url, "channel": m.channel, "duration": m.duration, "course": course,
        "theme": content.theme,
        "video": video, "home": home, "subtitle_style": style.to_dict() if style else None,
        "styles": styles or [], "api": api,
        "chapters": [asdict(c) for c in content.chapters],
        "marks": [mark_view(m, content) for m in marks or []],
        "slides": [{"start": round(x.start, 2), "end": round(x.end, 2), "src": files + x.image, "text": x.text}
                   for x in content.slides if x.image],
        "sentences": [{
            "id": s.id, "start": round(s.start, 2), "end": round(s.end, 2), "source": s.source, "target": s.target,
            "flags": s.flags, "source_original": s.source_original, "correction_note": s.correction_note,
            "segments": [{"start": round(g.start, 2), "end": round(g.end, 2), "source": g.source, "target": display_target(g.target)}
                         for g in s.segments],
            "words": [[w.text, round(w.start, 2), round(w.end, 2)] for w in s.words],
        } for s in content.sentences],
        "terms": [{"source": t.source, "target": t.target, "keep_source": t.keep_source, "status": t.status,
                   "explanation": t.explanation, "first": first_time.get(t.key)}
                  for t in lesson_terms(content, view)],
    }
    template = resources.files("lectern.assets").joinpath("lesson.html").read_text(encoding="utf-8")
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    return template.replace("__TITLE__", html.escape(m.title)).replace("__DATA__", payload)
