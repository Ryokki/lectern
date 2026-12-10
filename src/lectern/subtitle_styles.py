"""Subtitle Styles: named looks for the bilingual subtitles (burned video, .ass Export, study-page overlay).

Sizes, outlines and margins are in pixels *at 1080p*; they scale with the video height. Colours are "#RRGGBB".
User Styles live as JSON files in ~/.config/lectern/subtitle-styles/; the built-in "default" lives here.
A Lesson may pick a Style (lesson.json), else its Course (course.json in the Course folder), else the configured
default applies. lesson.json also records which Style the burned-in video was drawn with.
"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

from .config import CONFIG_PATH, Config

STYLES_DIR = CONFIG_PATH.parent / "subtitle-styles"
DEFAULT_ID = "default"
LAYOUTS = ("stacked", "split")      # stacked: both lines at the bottom; split: Chinese at the top, English at the bottom


@dataclass
class LineStyle:
    font: str = "Hiragino Sans GB"
    size: float = 62
    color: str = "#FFE500"
    outline_color: str = "#101010"
    outline: float = 2.6
    shadow: float = 1.2
    bold: bool = True
    spacing: float = 0


@dataclass
class SubtitleStyle:
    id: str = DEFAULT_ID
    name: str = "Lectern 默认"
    target: LineStyle = field(default_factory=LineStyle)
    source: LineStyle = field(default_factory=lambda: LineStyle(
        font="Helvetica Neue", size=44, color="#FFFFFF", outline=2.2, bold=False))
    layout: str = "stacked"
    target_first: bool = True       # stacked: Chinese line above the English line
    margin_v: float = 36
    box: bool = False               # draw a translucent box behind the text instead of an outline
    builtin: bool = False

    def to_dict(self) -> dict:
        return asdict(self)

    def fingerprint(self) -> str:
        """Changes whenever anything that affects the rendered subtitles changes."""
        d = self.to_dict()
        for k in ("id", "name", "builtin"):
            d.pop(k, None)
        return hashlib.sha1(json.dumps(d, sort_keys=True).encode()).hexdigest()[:12]

    @classmethod
    def from_dict(cls, d: dict) -> SubtitleStyle:
        def line(v, base: LineStyle) -> LineStyle:
            v = v or {}
            known = {f.name for f in fields(LineStyle)}
            return LineStyle(**{**asdict(base), **{k: v[k] for k in v if k in known}})
        base = cls()
        s = cls(
            id=str(d.get("id") or ""), name=str(d.get("name") or "未命名样式"),
            target=line(d.get("target"), base.target), source=line(d.get("source"), base.source),
            layout=d.get("layout") if d.get("layout") in LAYOUTS else "stacked",
            target_first=bool(d.get("target_first", True)), margin_v=float(d.get("margin_v", 36)),
            box=bool(d.get("box", False)),
        )
        for ln in (s.target, s.source):
            ln.color, ln.outline_color = _hex(ln.color, "#FFFFFF"), _hex(ln.outline_color, "#000000")
            ln.size = max(8.0, min(200.0, float(ln.size)))
            ln.outline, ln.shadow = max(0.0, float(ln.outline)), max(0.0, float(ln.shadow))
            ln.bold, ln.font = bool(ln.bold), str(ln.font).strip() or "Hiragino Sans GB"
        return s


def _hex(v: str, fallback: str) -> str:
    v = str(v or "").strip()
    return v.upper() if re.fullmatch(r"#[0-9A-Fa-f]{6}", v) else fallback


BUILTIN = SubtitleStyle(builtin=True)


def _preset(sid: str, name: str, target: dict, source: dict, **kw) -> SubtitleStyle:
    s = SubtitleStyle.from_dict({"name": name, "target": target, "source": source, **kw})
    s.id, s.builtin = sid, True
    return s


_ZH, _EN = "Hiragino Sans GB", "Helvetica Neue"   # PingFang SC renders as tofu in libass (ffmpeg burn)
# Recommended presets, following broadcast practice (Netflix/BBC): white or near-white text, thin dark outline or a
# translucent box, the line you read most at ~8% of the frame height, the other line ~70% of that and dimmer, kept
# inside the title-safe area. Read-only; duplicate one to tweak it.
PRESETS = [
    _preset("classic", "经典白字（推荐）",
            dict(font=_ZH, size=58, color="#FFFFFF", outline_color="#000000", outline=2.4, shadow=1.0, bold=True),
            dict(font=_EN, size=40, color="#D6D6D6", outline_color="#000000", outline=2.0, shadow=0.8, bold=False),
            margin_v=42),
    _preset("boxed", "半透明底框",
            dict(font=_ZH, size=54, color="#FFFFFF", outline=3, shadow=0, bold=False),
            dict(font=_EN, size=38, color="#E2E2E2", outline=3, shadow=0, bold=False),
            box=True, margin_v=46),
    _preset("listening", "英文为主 · 练听力",
            dict(font=_ZH, size=42, color="#CFCFCF", outline_color="#000000", outline=2.0, shadow=0.8, bold=False),
            dict(font=_EN, size=54, color="#FFFFFF", outline_color="#000000", outline=2.4, shadow=1.0, bold=False),
            target_first=False, margin_v=42),
    _preset("warm-blue", "暖白 + 灰蓝英文",
            dict(font=_ZH, size=58, color="#FFF4DC", outline_color="#14110A", outline=2.4, shadow=1.0, bold=True),
            dict(font="Avenir Next", size=40, color="#A9C7E2", outline_color="#0B1520", outline=2.2, shadow=0.8, bold=False),
            margin_v=42),
    _preset("serif", "宋体 · 电影感",
            dict(font="Songti SC", size=60, color="#F7F7F2", outline_color="#000000", outline=2.2, shadow=1.4, bold=True),
            dict(font="Avenir Next", size=42, color="#D8D8D8", outline_color="#000000", outline=2.0, shadow=1.0, bold=False),
            margin_v=48),
    _preset("large", "大字高对比",
            dict(font=_ZH, size=70, color="#FFFFFF", outline_color="#000000", outline=3.4, shadow=1.4, bold=True),
            dict(font=_EN, size=48, color="#F2F2F2", outline_color="#000000", outline=2.8, shadow=1.2, bold=False),
            margin_v=40),
]
BUILTINS = [BUILTIN, *PRESETS]
BUILTIN_IDS = {b.id for b in BUILTINS}


# ---------- storage ----------

def _path(sid: str, root: Path) -> Path:
    if not re.fullmatch(r"[\w\-]+", sid) or sid in BUILTIN_IDS:
        raise ValueError(f"Invalid style id: {sid!r}")
    return root / f"{sid}.json"


def list_styles(root: Path = STYLES_DIR) -> list[SubtitleStyle]:
    out = list(BUILTINS)
    if root.is_dir():
        for p in sorted(root.glob("*.json")):
            try:
                s = SubtitleStyle.from_dict(json.loads(p.read_text(encoding="utf-8")))
            except (ValueError, TypeError, json.JSONDecodeError):
                continue
            if p.stem in BUILTIN_IDS:
                continue
            s.id = p.stem
            out.append(s)
    return out


def get_style(sid: str, root: Path = STYLES_DIR) -> SubtitleStyle | None:
    return next((s for s in list_styles(root) if s.id == sid), None)


def new_id(name: str, root: Path = STYLES_DIR) -> str:
    base = unicodedata.normalize("NFKC", name).lower()
    base = re.sub(r"[^\w]+", "-", base, flags=re.ASCII).strip("-") or "style"
    sid, n = base, 2
    while sid in BUILTIN_IDS or (root / f"{sid}.json").exists():
        sid, n = f"{base}-{n}", n + 1
    return sid


def save_style(style: SubtitleStyle, root: Path = STYLES_DIR) -> SubtitleStyle:
    if not style.id or style.id in BUILTIN_IDS:
        style.id = new_id(style.name, root)
    p = _path(style.id, root)
    root.mkdir(parents=True, exist_ok=True)
    d = style.to_dict()
    d.pop("builtin", None)
    p.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    return style


def delete_style(sid: str, root: Path = STYLES_DIR) -> None:
    p = _path(sid, root)
    if p.exists():
        p.unlink()


# ---------- which Style a Lesson / Course uses ----------

def _read(p: Path) -> dict:
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _update(p: Path, **kv) -> None:
    data = _read(p)
    for k, v in kv.items():
        if v in ("", None):
            data.pop(k, None)
        else:
            data[k] = v
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def course_style_id(workspace: Path, course: str | None) -> str:
    return str(_read(workspace / course / "course.json").get("subtitle_style") or "") if course else ""


def set_course_style(workspace: Path, course: str, sid: str) -> None:
    _update(workspace / course / "course.json", subtitle_style=sid)


def lesson_style_id(lesson_dir: Path | None) -> str:
    return str(_read(lesson_dir / "lesson.json").get("subtitle_style") or "") if lesson_dir else ""


def set_lesson_style(lesson_dir: Path, sid: str) -> None:
    _update(lesson_dir / "lesson.json", subtitle_style=sid)


def record_burn(lesson_dir: Path, style: SubtitleStyle) -> None:
    _update(lesson_dir / "lesson.json", burned_style={"id": style.id, "name": style.name, "fingerprint": style.fingerprint()})


def burned_style(lesson_dir: Path) -> dict | None:
    return _read(lesson_dir / "lesson.json").get("burned_style")


def resolve_with_source(cfg: Config, course: str | None, lesson_dir: Path | None = None,
                        root: Path = STYLES_DIR) -> tuple[SubtitleStyle, str]:
    """The Style to draw with, and where the choice came from: "lesson", "course" or "default"."""
    for src, sid in (("lesson", lesson_style_id(lesson_dir)), ("course", course_style_id(cfg.workspace, course)),
                     ("default", cfg.export.subtitle_style)):
        if sid and (s := get_style(sid, root)):
            return s, src
    return BUILTIN, "default"


def resolve(cfg: Config, course: str | None, lesson_dir: Path | None = None, root: Path = STYLES_DIR) -> SubtitleStyle:
    return resolve_with_source(cfg, course, lesson_dir, root)[0]


# ---------- ASS ----------

def _ass_colour(hex_rgb: str, alpha: int = 0) -> str:
    r, g, b = hex_rgb[1:3], hex_rgb[3:5], hex_rgb[5:7]
    return f"&H{alpha:02X}{b}{g}{r}".upper()


def ass_styles(style: SubtitleStyle, height: int) -> list[str]:
    """`Style:` lines named Target and Source for a video of the given height."""
    k = height / 1080
    out = []
    for name, ln in (("Target", style.target), ("Source", style.source)):
        top = style.layout == "split" and name == "Target"
        if style.box:   # BorderStyle 3: opaque box in OutlineColour, padded by Outline
            border, outline_col, back = 3, _ass_colour("#000000", 0x60), _ass_colour("#000000", 0x60)
            outline = max(4.0, ln.outline * 2)
        else:
            border, outline_col, back = 1, _ass_colour(ln.outline_color), _ass_colour("#000000", 0x80)
            outline = ln.outline
        out.append(
            f"Style: {name},{ln.font},{round(ln.size * k)},{_ass_colour(ln.color)},&H00FFFFFF,{outline_col},{back},"
            f"{-1 if ln.bold else 0},0,0,0,100,100,{round(ln.spacing * k, 1)},0,{border},{round(outline * k, 1)},"
            f"{round(ln.shadow * k, 1)},{8 if top else 2},{round(60 * k)},{round(60 * k)},{round(style.margin_v * k)},1")
    return out


def ass_dialogue(style: SubtitleStyle, start: str, end: str, zh: str, en: str) -> list[str]:
    if style.layout == "split":
        return [f"Dialogue: 0,{start},{end},Target,,0,0,0,,{zh}\n", f"Dialogue: 0,{start},{end},Source,,0,0,0,,{en}\n"]
    if style.target_first:
        return [f"Dialogue: 0,{start},{end},Target,,0,0,0,,{zh}\\N{{\\rSource}}{en}\n"]
    return [f"Dialogue: 0,{start},{end},Source,,0,0,0,,{en}\\N{{\\rTarget}}{zh}\n"]


def from_ass(text: str, name: str) -> SubtitleStyle:
    """Turn an existing .ass template into a Style. Styles named Target/Chinese/中文 and Source/English/英文."""
    info, styles = {}, {}
    fmt: list[str] = []
    section = ""
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("["):
            section = line.lower()
            continue
        if ":" not in line or line.startswith(";"):
            continue
        key, val = (x.strip() for x in line.split(":", 1))
        if section == "[script info]":
            info[key.lower()] = val
        elif section.startswith("[v4") and key.lower() == "format":
            fmt = [f.strip().lower() for f in val.split(",")]
        elif section.startswith("[v4") and key.lower() == "style" and fmt:
            parts = [p.strip() for p in val.split(",", len(fmt) - 1)]
            styles[parts[0].lower()] = dict(zip(fmt, parts))
    pick = lambda *names: next((styles[n] for n in names if n in styles), None)  # noqa: E731
    zh, en = pick("target", "chinese", "中文", "zh", "cn"), pick("source", "english", "英文", "en")
    if not zh or not en:
        raise ValueError("模板里要有中文和英文两个样式（名为 Chinese/English 或 Target/Source）")
    try:
        k = 1080 / float(info.get("playresy") or 288)
    except ValueError:
        k = 1080 / 288
    scaled = info.get("scaledborderandshadow", "yes").lower() == "yes"
    kb = k if scaled else 1.0

    def colour(v: str, fallback: str) -> str:
        m = re.fullmatch(r"&H([0-9A-Fa-f]{0,2})([0-9A-Fa-f]{6})&?", v.strip())
        if not m:
            return fallback
        bgr = m.group(2)
        return f"#{bgr[4:6]}{bgr[2:4]}{bgr[0:2]}".upper()

    def num(d: dict, key: str, default: float = 0.0) -> float:
        try:
            return float(d.get(key, default))
        except ValueError:
            return default

    def line(d: dict) -> LineStyle:
        return LineStyle(
            font=d.get("fontname", "Hiragino Sans GB"), size=round(num(d, "fontsize", 40) * k, 1),
            color=colour(d.get("primarycolour", ""), "#FFFFFF"),
            outline_color=colour(d.get("outlinecolour", ""), "#000000"),
            outline=round(num(d, "outline") * kb, 1), shadow=round(num(d, "shadow") * kb, 1),
            bold=num(d, "bold") != 0, spacing=round(num(d, "spacing") * k, 1))

    zh_top = d_align(zh) >= 7 and d_align(en) <= 3
    zmv, emv = num(zh, "marginv"), num(en, "marginv")
    return SubtitleStyle(
        id="", name=name, target=line(zh), source=line(en),
        layout="split" if zh_top else "stacked",
        target_first=True if zh_top else zmv >= emv,
        margin_v=round(min(zmv, emv) * k if not zh_top else max(zmv, emv) * k, 1),
        box=num(zh, "borderstyle", 1) == 3,
    )


def d_align(d: dict) -> int:
    try:
        return int(d.get("alignment", 2))
    except ValueError:
        return 2
