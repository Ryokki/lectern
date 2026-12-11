"""Domain model. Terms follow CONTEXT.md (Lesson, Sentence, Segment, Chapter, Glossary, Term...)."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field, fields
from typing import Any

# Review flags put on a Sentence so a human knows where to look.
FLAG_LOW_CONFIDENCE = "low_confidence"   # recogniser was unsure about some words
FLAG_CORRECTED = "corrected"             # correct Stage changed the Source text
FLAG_REWRITTEN = "rewritten"             # review pass changed the Translation
FLAG_TOO_FAST = "too_fast"               # reading speed above limit
FLAG_TOO_LONG = "too_long"               # a Segment line exceeds layout limits
FLAG_TERM_MISMATCH = "term_mismatch"     # confirmed Term not rendered as agreed
FLAG_EDITED = "edited"            # the learner replaced the translation (Learner record)
FLAG_UNTRANSLATED = "untranslated"       # translation failed after retries


def _from_dict(cls, data: dict[str, Any]):
    names = {f.name for f in fields(cls)}
    return cls(**{k: v for k, v in data.items() if k in names})


@dataclass
class Word:
    text: str
    start: float
    end: float
    prob: float | None = None

    def to_list(self) -> list:
        return [self.text, round(self.start, 3), round(self.end, 3),
                None if self.prob is None else round(self.prob, 3)]

    @classmethod
    def from_list(cls, row: list) -> "Word":
        return cls(row[0], row[1], row[2], row[3] if len(row) > 3 else None)


@dataclass
class Segment:
    """One screenful of bilingual subtitle; a contiguous piece of a Sentence."""
    start: float
    end: float
    source: str
    target: str


@dataclass
class Sentence:
    id: int
    start: float
    end: float
    source: str
    words: list[Word] = field(default_factory=list)
    target: str = ""
    source_original: str | None = None      # Source text before the correct Stage, if changed
    correction_note: str = ""
    target_draft: str | None = None         # first-pass Translation, if review rewrote it
    review_note: str = ""
    segments: list[Segment] = field(default_factory=list)
    flags: list[str] = field(default_factory=list)

    @property
    def duration(self) -> float:
        return max(0.0, self.end - self.start)

    def flag(self, name: str) -> None:
        if name not in self.flags:
            self.flags.append(name)

    def unflag(self, name: str) -> None:
        if name in self.flags:
            self.flags.remove(name)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["words"] = [w.to_list() for w in self.words]
        return d

    @classmethod
    def from_dict(cls, data: dict) -> "Sentence":
        s = _from_dict(cls, data)
        s.words = [Word.from_list(w) for w in data.get("words", [])]
        s.segments = [_from_dict(Segment, x) for x in data.get("segments", [])]
        return s


@dataclass
class Chapter:
    title: str
    title_source: str
    start: float
    end: float
    summary: str
    first_sentence: int
    last_sentence: int


@dataclass
class Slide:
    """One slide (or other text-bearing still) shown in the video from `start` to `end`."""
    start: float
    end: float
    at: float                                # time of the kept frame (the fullest view of the slide)
    image: str = ""                          # relative to the Lesson dir
    text: list[str] = field(default_factory=list)   # OCR lines, logos/watermarks removed


@dataclass
class Media:
    title: str = ""
    description: str = ""
    url: str = ""
    channel: str = ""
    duration: float = 0.0
    width: int = 0
    height: int = 0
    video_file: str = ""                     # relative to the Lesson dir
    audio_file: str = ""
    captions_file: str = ""                  # human captions, if the platform had them
    transcript_source: str = ""              # "captions" or "asr:<model>"


@dataclass
class Content:
    """Everything the Stages derive from the media. Regenerable."""
    source_language: str = "English"
    target_language: str = "Simplified Chinese"
    media: Media = field(default_factory=Media)
    theme: str = ""                          # one-paragraph description of what the Lesson teaches
    sentences: list[Sentence] = field(default_factory=list)
    chapters: list[Chapter] = field(default_factory=list)
    slides: list[Slide] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "version": 1,
            "source_language": self.source_language,
            "target_language": self.target_language,
            "media": asdict(self.media),
            "theme": self.theme,
            "sentences": [s.to_dict() for s in self.sentences],
            "chapters": [asdict(c) for c in self.chapters],
            "slides": [asdict(x) for x in self.slides],
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Content":
        return cls(
            source_language=data.get("source_language", "English"),
            target_language=data.get("target_language", "Simplified Chinese"),
            media=_from_dict(Media, data.get("media", {})),
            theme=data.get("theme", ""),
            sentences=[Sentence.from_dict(s) for s in data.get("sentences", [])],
            chapters=[_from_dict(Chapter, c) for c in data.get("chapters", [])],
            slides=[_from_dict(Slide, x) for x in data.get("slides", [])],
        )


STUCK_OPEN = "open"    # the learner did not understand here and has not resolved it
STUCK_DONE = "done"    # ... and has since understood it


@dataclass
class Mark:
    """The learner's own mark on one Sentence: 没懂 (`stuck`) and/or a note, plus the explanations asked for.

    Anchored by the Sentence's time range and Source text as they were when the mark was made, so it survives
    re-running Stages; `sentence` (the id at that time) is only a shortcut."""
    id: str
    sentence: int
    start: float
    end: float
    source: str
    stuck: str = ""                          # "" | open | done
    note: str = ""
    thread: list[dict] = field(default_factory=list)   # [{"q", "a", "model", "at"}]; q == "" for the first one
    created: str = ""
    resolved: str = ""

    @property
    def empty(self) -> bool:
        return not self.stuck and not self.note

    def place(self, sentences: list["Sentence"]) -> tuple[int | None, bool]:
        """Index of the Sentence this mark belongs to now, and whether that Sentence's text has changed since.

        Same id and text → that Sentence; otherwise the one overlapping the original time range most
        (text unchanged wins a tie); None when nothing overlaps."""
        for i, s in enumerate(sentences):
            if s.id == self.sentence and s.source == self.source:
                return i, False
        best, score = None, (0.0, False)
        for i, s in enumerate(sentences):
            overlap = min(s.end, self.end) - max(s.start, self.start)
            if overlap > 0 and (overlap, s.source == self.source) > score:
                best, score = i, (overlap, s.source == self.source)
        return best, best is not None and sentences[best].source != self.source


@dataclass
class LearnerRecord:
    """What the learner produces. Never touched by re-running a Stage.

    `edits` maps a Sentence id to the learner's own translation: {"source": <source text it was made for>,
    "target": ..., "at": ...}. An edit whose source no longer matches the Sentence is stale and not applied.
    `reviewed` maps a Sentence id to the source text the learner accepted as-is. `marks`: see Mark."""
    marks: list[Mark] = field(default_factory=list)
    edits: dict[str, dict] = field(default_factory=dict)
    reviewed: dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {"version": 1, "marks": [asdict(m) for m in self.marks], "edits": self.edits, "reviewed": self.reviewed}

    @classmethod
    def from_dict(cls, data: dict) -> "LearnerRecord":
        # older files have empty "notes" / "bookmarks" lists, which were never written to: ignored
        return cls(marks=[_from_dict(Mark, m) for m in data.get("marks", [])],
                   edits=data.get("edits", {}), reviewed=data.get("reviewed", {}))

    def mark(self, mid: str) -> Mark | None:
        return next((m for m in self.marks if m.id == mid), None)

    def edit_for(self, s: "Sentence") -> str | None:
        e = self.edits.get(str(s.id))
        return e["target"] if e and e.get("source") == s.source else None

    def is_reviewed(self, s: "Sentence") -> bool:
        return self.reviewed.get(str(s.id)) == s.source or self.edit_for(s) is not None


CANDIDATE = "candidate"
CONFIRMED = "confirmed"


@dataclass
class Term:
    source: str
    target: str
    explanation: str = ""
    keep_source: bool = False                # render the source form (e.g. "mmap") instead of a translation
    status: str = CANDIDATE                  # candidate (Content) | confirmed (Learner record)
    aliases: list[str] = field(default_factory=list)   # other spellings / likely mis-hearings
    first_seen: str = ""                     # "<lesson>@<seconds>"
    conflict: str = ""                       # set when Stages proposed different translations

    @property
    def key(self) -> str:
        return self.source.strip().lower()

    @property
    def rendering(self) -> str:
        return self.source if self.keep_source else self.target

    def to_dict(self) -> dict:
        d = {"source": self.source, "target": self.target}
        if self.keep_source:
            d["keep_source"] = True
        if self.explanation:
            d["explanation"] = self.explanation
        d["status"] = self.status
        if self.aliases:
            d["aliases"] = self.aliases
        if self.first_seen:
            d["first_seen"] = self.first_seen
        if self.conflict:
            d["conflict"] = self.conflict
        return d

    @classmethod
    def from_dict(cls, data: dict) -> "Term":
        t = _from_dict(cls, data)
        t.source = str(t.source)
        t.target = str(t.target or "")
        t.aliases = [str(a) for a in (t.aliases or [])]
        return t
