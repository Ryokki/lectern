"""Subtitle file Exports: bilingual .ass (with the Style preset) and .srt files."""

from __future__ import annotations

import re
from pathlib import Path

from ..layout import display_target
from ..model import Content

DEFAULT_STYLE = """\
[Script Info]
; Lectern built-in Style preset
Title: {title}
ScriptType: v4.00+
WrapStyle: 0
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709
PlayResX: {w}
PlayResY: {h}

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Target,Hiragino Sans GB,{zh_size},&H0000E5FF,&H00FFFFFF,&H00101010,&H80000000,1,0,0,0,100,100,0,0,1,{outline},{shadow},2,{margin_lr},{margin_lr},{margin_v},1
Style: Source,Helvetica Neue,{en_size},&H00FFFFFF,&H00FFFFFF,&H00101010,&H80000000,0,0,0,0,100,100,0,0,1,{outline_en},{shadow},2,{margin_lr},{margin_lr},{margin_v},1
"""
EVENTS_HEADER = """
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def _style_header(content: Content, custom: str = "") -> str:
    if custom:
        text = Path(custom).expanduser().read_text(encoding="utf-8-sig")
        head = text.split("[Events]")[0].rstrip() + "\n"
        if "Style: Target," not in head or "Style: Source," not in head:
            raise ValueError("Custom style must define styles named 'Target' and 'Source'")
        return head
    m = content.media
    w, h = (m.width or 1920), (m.height or 1080)
    k = h / 1080
    return DEFAULT_STYLE.format(
        title=m.title.replace("\n", " ")[:80], w=w, h=h,
        zh_size=round(62 * k), en_size=round(44 * k), outline=round(2.6 * k, 1), outline_en=round(2.2 * k, 1),
        shadow=round(1.2 * k, 1), margin_lr=round(60 * k), margin_v=round(36 * k),
    )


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


def write_ass(content: Content, path: Path, custom_style: str = "") -> None:
    lines = [_style_header(content, custom_style), EVENTS_HEADER.lstrip("\n")]
    for seg in segments(content):
        zh = _ass_escape(display_target(seg.target))
        en = _ass_escape(seg.source)
        lines.append(f"Dialogue: 0,{ass_time(seg.start)},{ass_time(seg.end)},Target,,0,0,0,,{zh}\\N{{\\rSource}}{en}\n")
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
