"""Subtitle file Exports: bilingual .ass (with the Style preset) and .srt files."""

from __future__ import annotations

import re
from pathlib import Path

from ..layout import display_target
from ..model import Content
from ..subtitle_styles import BUILTIN, SubtitleStyle, ass_dialogue, ass_styles

HEADER = """\
[Script Info]
; Lectern Subtitle Style: {style_name}
Title: {title}
ScriptType: v4.00+
WrapStyle: 0
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709
PlayResX: {w}
PlayResY: {h}

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
{styles}
"""
EVENTS_HEADER = """
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def _style_header(content: Content, custom: str = "", style: SubtitleStyle = BUILTIN) -> str:
    if custom:
        text = Path(custom).expanduser().read_text(encoding="utf-8-sig")
        head = text.split("[Events]")[0].rstrip() + "\n"
        if "Style: Target," not in head or "Style: Source," not in head:
            raise ValueError("Custom style must define styles named 'Target' and 'Source'")
        return head
    m = content.media
    w, h = (m.width or 1920), (m.height or 1080)
    return HEADER.format(style_name=style.name, title=m.title.replace("\n", " ")[:80], w=w, h=h,
                         styles="\n".join(ass_styles(style, h)))


def ass_time(t: float) -> str:
    t = max(0.0, t)
    cs = int(round(t * 100))
    h, cs = divmod(cs, 360000)
    m, cs = divmod(cs, 6000)
    s, cs = divmod(cs, 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def srt_time(t: float) -> str:
    ms = int(round(max(0.0, t) * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _ass_escape(text: str) -> str:
    return re.sub(r"[{}]", "", text).replace("\n", " ")


def segments(content: Content):
    for s in content.sentences:
        for seg in s.segments:
            yield seg


def write_ass(content: Content, path: Path, custom_style: str = "", style: SubtitleStyle = BUILTIN) -> None:
    lines = [_style_header(content, custom_style, style), EVENTS_HEADER.lstrip("\n")]
    layout = BUILTIN if custom_style else style     # a raw .ass file brings its own layout: keep the classic event
    for seg in segments(content):
        zh = _ass_escape(display_target(seg.target))
        en = _ass_escape(seg.source)
        lines += ass_dialogue(layout, ass_time(seg.start), ass_time(seg.end), zh, en)
    path.write_text("".join(lines), encoding="utf-8")


def write_srt(content: Content, path: Path, which: str) -> None:
    out = []
    for i, seg in enumerate(segments(content), 1):
        if which == "bilingual":
            text = f"{display_target(seg.target)}\n{seg.source}"
        elif which == "source":
            text = seg.source
        else:
            text = display_target(seg.target)
        out.append(f"{i}\n{srt_time(seg.start)} --> {srt_time(seg.end)}\n{text}\n")
    path.write_text("\n".join(out), encoding="utf-8")
