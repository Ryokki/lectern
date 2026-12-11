"""notes.md Export: Obsidian-friendly study notes (chapters, summaries, glossary, bilingual transcript)."""

from __future__ import annotations

import os
import re
from pathlib import Path

from ..glossary import GlossaryView
from ..explain import split_answer
from ..model import (FLAG_CORRECTED, FLAG_LOW_CONFIDENCE, FLAG_TERM_MISMATCH, FLAG_UNTRANSLATED, STUCK_DONE,
                     STUCK_OPEN, Content, Mark)
from ..util import fmt_time

ATTENTION = {
    FLAG_CORRECTED: "识别已修正",
    FLAG_LOW_CONFIDENCE: "识别置信度低",
    FLAG_TERM_MISMATCH: "术语未按术语表",
    FLAG_UNTRANSLATED: "未翻译",
}
PARAGRAPH_SENTENCES = 4


def time_link(content: Content, t: float) -> str:
    url = content.media.url
    label = fmt_time(t)
    if "youtube.com" in url or "youtu.be" in url:
        sep = "&" if "?" in url else "?"
        return f"[{label}]({url}{sep}t={int(t)}s)"
    if "bilibili.com" in url:
        sep = "&" if "?" in url else "?"
        return f"[{label}]({url}{sep}t={int(t)})"
    return f"`{label}`"


def lesson_terms(content: Content, view: GlossaryView):
    """Terms that occur in this Lesson, in order of first occurrence."""
    seen = {}
    for s in content.sentences:
        for t in view.find(s.source):
            seen.setdefault(t.key, (s.start, t))
    return [t for _, t in sorted(seen.values(), key=lambda x: x[0])]


def annotate_first(text: str, terms, done: set) -> str:
    """First occurrence of a translated Term in the notes gets its source form: 缓冲池（buffer pool）."""
    for t in terms:
        if t.key in done or t.keep_source or not t.target or t.target == t.source:
            continue
        i = text.find(t.target)
        if i >= 0:
            text = text[: i + len(t.target)] + f"（{t.source}）" + text[i + len(t.target):]
            done.add(t.key)
    return text


def mark_lines(content: Content, m: Mark, t: float, stale: bool = False) -> list[str]:
    """A Mark as Obsidian callouts: the learner's note, and the 没懂 with its explanations (folded)."""
    out = []
    changed = f"（原句已变化，当时是：{m.source}）" if stale else ""
    if m.note:
        out += [f"> [!note] ✎ 笔记 {time_link(content, t)}{changed}", *[f"> {x}" for x in m.note.splitlines()], ""]
        changed = ""
    if m.stuck:
        state = "已弄懂" if m.stuck == STUCK_DONE else "未解决"
        out.append(f"> [!question]- ❓ 没懂 {time_link(content, t)}（{state}）{changed}")
        for k, turn in enumerate(m.thread):
            body, _ = split_answer(turn["a"])
            if k:
                out.append(">")
            if turn.get("q"):
                out.append(f"> **问：** {turn['q']}")
            out += [f"> {x}" if x.strip() else ">" for x in body.splitlines()]
        out.append("")
    return out


def write_notes(content: Content, view: GlossaryView, path: Path, course: str | None, lesson: str,
                lesson_dir: Path | None = None, marks: list[Mark] | None = None) -> None:
    m = content.media
    placed: dict[int, list[tuple[Mark, bool]]] = {}       # Sentence id -> its marks
    lost = []
    for mk in marks or []:
        i, stale = mk.place(content.sentences)
        if i is None:
            lost.append(mk)
        else:
            placed.setdefault(content.sentences[i].id, []).append((mk, stale))
    slides = [x for x in content.slides if x.image] if lesson_dir else []
    next_slide = 0
    terms = lesson_terms(content, view)
    out = [
        "---",
        f'title: "{m.title.replace(chr(34), chr(39))}"',
        f"source: {m.url or m.video_file}",
        *( [f"course: {course}"] if course else [] ),
        f"lesson: {lesson}",
        f"duration: {fmt_time(m.duration)}",
        f"transcript: {m.transcript_source}",
        "tags: [lectern]",
        "---",
        "",
        f"# {m.title}",
        "",
    ]
    if content.theme:
        out += [f"> {content.theme}", ""]

    if content.chapters:
        out += ["## 目录", ""]
        for ch in content.chapters:
            out.append(f"- {time_link(content, ch.start)} {ch.title}")
        out.append("")

    if terms:
        out += ["## 术语", "", "| 术语 | 译法 | 解释 |", "|---|---|---|"]
        for t in terms:
            render = "保留英文" if t.keep_source else t.target
            mark = "" if t.status == "confirmed" else " ·"
            out.append(f"| {t.source} | {render}{mark} | {t.explanation.replace('|', '/')} |")
        out += ["", "<small>· 表示候选术语，尚未确认</small>", ""]

    done: set = set()
    by_id = {s.id: s for s in content.sentences}
    chapters = content.chapters or []
    if not chapters:
        from ..model import Chapter
        s0, s1 = content.sentences[0], content.sentences[-1]
        chapters = [Chapter("全文", "Transcript", s0.start, s1.end, "", s0.id, s1.id)]

    attention = []
    for ch in chapters:
        out += [f"## {ch.title}", f"*{ch.title_source}* · {time_link(content, ch.start)}", ""]
        if ch.summary:
            out += [f"**要点**：{ch.summary}", ""]
        ids = [i for i in range(ch.first_sentence, ch.last_sentence + 1) if i in by_id]
        for k in range(0, len(ids), PARAGRAPH_SENTENCES):
            group = [by_id[i] for i in ids[k:k + PARAGRAPH_SENTENCES]]
            while next_slide < len(slides) and slides[next_slide].start < group[-1].end:
                x = slides[next_slide]
                src = os.path.relpath(lesson_dir / x.image, path.parent).replace(os.sep, "/")
                alt = " · ".join(x.text[:2]).replace("[", "(").replace("]", ")")
                out += [f"![{alt}]({src})", ""]
                next_slide += 1
            zh_parts = []
            for s in group:
                part = s.target
                marks = [ATTENTION[f] for f in s.flags if f in ATTENTION]
                if marks:
                    part = f"=={part}=="
                    attention.append((s, marks))
                zh_parts.append(part)
            zh = annotate_first("".join(zh_parts), terms, done)
            en = " ".join(s.source for s in group)
            out += [f"{time_link(content, group[0].start)} {zh}", "", f"> {en}", ""]
            for s in group:
                for mk, stale in placed.get(s.id, []):
                    out += mark_lines(content, mk, s.start, stale)

    if attention:
        out += ["## 需要留意的句子", "", "高亮（==…==）的句子经过自动修正或可能有问题，建议对照原视频确认：", ""]
        for s, marks in attention:
            line = f"- {time_link(content, s.start)} {'、'.join(marks)}：{s.source}"
            if s.source_original:
                line += f"（原识别：{s.source_original}）"
            out.append(line)
        out.append("")

    if lost:
        out += ["## 找不到原句的标记", "", "重新处理后，这些标记对应的句子已经不在字幕稿里：", ""]
        for mk in lost:
            out += [f"*{mk.source}*", "", *mark_lines(content, mk, mk.start)]

    path.write_text(re.sub(r"\n{3,}", "\n\n", "\n".join(out)), encoding="utf-8")
