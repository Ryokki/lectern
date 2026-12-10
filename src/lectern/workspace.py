"""Workspace layout: <workspace>/<course>/<lesson>/ (standalone Lessons live under _standalone/)."""

from __future__ import annotations

import json
import re
import time
from pathlib import Path

from .glossary import Glossary, GlossaryView
from .model import Content, LearnerRecord

STANDALONE = "_standalone"
# file stems that say nothing about the lecture; name it after its folder instead
GENERIC_STEMS = {"video", "audio", "movie", "output", "input", "lecture"}


def slugify(text: str, max_len: int = 60) -> str:
    text = re.sub(r"[^\w\-]+", "-", text.strip().lower(), flags=re.UNICODE)
    text = re.sub(r"-{2,}", "-", text).strip("-")
    return text[:max_len].strip("-") or "lesson"


def _write_json(path: Path, data: dict) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(path)


class Lesson:
    def __init__(self, workspace: Path, dir: Path):
        self.workspace = workspace
        self.dir = dir
        self.course = None if dir.parent.name == STANDALONE else dir.parent.name
        self.name = dir.name
        self.content = Content()
        self.learner = LearnerRecord()
        self.state: dict = {}

    # ---------- paths ----------
    @property
    def media_dir(self) -> Path:
        return self.dir / "media"

    @property
    def cache_dir(self) -> Path:
        return self.dir / "cache"

    @property
    def exports_dir(self) -> Path:
        return self.dir / "exports"

    @property
    def course_glossary_path(self) -> Path | None:
        return None if self.course is None else self.dir.parent / "glossary.yaml"

    @property
    def global_glossary_path(self) -> Path:
        return self.workspace / "glossary.yaml"

    def path(self, rel: str) -> Path:
        return self.dir / rel

    # ---------- glossary ----------
    def writable_glossary(self) -> Glossary:
        """Where new candidate Terms go: the Course Glossary, or the global one for standalone Lessons."""
        return Glossary.load(self.course_glossary_path or self.global_glossary_path)

    def glossary_view(self) -> GlossaryView:
        layers = [Glossary.load(self.global_glossary_path)]
        if self.course_glossary_path:
            layers.append(Glossary.load(self.course_glossary_path))
        return GlossaryView(*layers)

    # ---------- persistence ----------
    @classmethod
    def create(cls, workspace: Path, course: str | None, name: str) -> "Lesson":
        parent = workspace / (slugify(course) if course else STANDALONE)
        lesson = cls(workspace, parent / slugify(name))
        for d in (lesson.dir, lesson.media_dir, lesson.cache_dir, lesson.exports_dir):
            d.mkdir(parents=True, exist_ok=True)
        if (lesson.dir / "content.json").exists():
            lesson.load()
        return lesson

    @classmethod
    def open(cls, dir: Path, workspace: Path) -> "Lesson":
        dir = dir.resolve()
        if not (dir / "content.json").exists():
            raise FileNotFoundError(f"{dir} is not a Lesson (no content.json)")
        lesson = cls(workspace, dir)
        lesson.load()
        return lesson

    def load(self) -> None:
        p = self.dir / "content.json"
        if p.exists():
            self.content = Content.from_dict(json.loads(p.read_text(encoding="utf-8")))
        p = self.dir / "learner.json"
        if p.exists():
            self.learner = LearnerRecord.from_dict(json.loads(p.read_text(encoding="utf-8")))
        p = self.dir / "state.json"
        if p.exists():
            self.state = json.loads(p.read_text(encoding="utf-8"))

    def save(self) -> None:
        _write_json(self.dir / "content.json", self.content.to_dict())
        _write_json(self.dir / "state.json", self.state)
        if not (self.dir / "learner.json").exists():
            _write_json(self.dir / "learner.json", self.learner.to_dict())

    def save_learner(self) -> None:
        _write_json(self.dir / "learner.json", self.learner.to_dict())

    def content_for_export(self) -> Content:
        """Content with the learner's own translations applied on top (Content itself is never changed)."""
        from .layout import fallback_split, segments_from_pieces, single_segment
        from .model import FLAG_EDITED
        c = Content.from_dict(self.content.to_dict())
        for s in c.sentences:
            new = self.learner.edit_for(s)
            if new is None or new == s.target:
                continue
            s.target = new
            n = len(s.segments)
            s.segments = single_segment(s) if n <= 1 else segments_from_pieces(s, *fallback_split(s, n))
            s.flag(FLAG_EDITED)
        return c

    # ---------- stage state ----------
    def stage_done(self, stage: str) -> bool:
        return bool(self.state.get("stages", {}).get(stage, {}).get("done"))

    def mark_stage(self, stage: str, done: bool, **info) -> None:
        stages = self.state.setdefault("stages", {})
        stages[stage] = {"done": done, "at": time.strftime("%Y-%m-%d %H:%M:%S"), **info}

    def stage_data(self, stage: str) -> dict:
        """Scratch data a Stage keeps between runs (e.g. translation checkpoints)."""
        p = self.cache_dir / f"{stage}.json"
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}

    def save_stage_data(self, stage: str, data: dict) -> None:
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        _write_json(self.cache_dir / f"{stage}.json", data)


def resolve_target(target: str, workspace: Path, course: str | None, name: str | None) -> tuple["Lesson", str]:
    """A Lesson dir, a URL or a local video file → (Lesson, source to fetch; "" for an existing Lesson)."""
    from .media import is_url
    p = Path(target).expanduser()
    if p.is_dir() and (p / "content.json").exists():
        return Lesson.open(p, workspace), ""
    if not is_url(target) and not p.is_file():
        raise ValueError(f"{target} is neither a URL, a video file, nor a Lesson directory")
    if not name:
        generic = p.stem.lower() in GENERIC_STEMS
        name = (p.parent.name if generic else p.stem) if p.is_file() else _name_from_url(target)
    return Lesson.create(workspace, course, name), (str(p.resolve()) if p.is_file() else target)


def _name_from_url(url: str) -> str:
    m = re.search(r"(?:v=|youtu\.be/|video/)([\w-]{6,})", url)
    return m.group(1) if m else slugify(url.rstrip("/").split("/")[-1] or "lesson")
