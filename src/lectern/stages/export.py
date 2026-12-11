"""export: lesson.html (main), burned-in video, .ass/.srt subtitles, notes.md."""

from __future__ import annotations

from .. import subtitle_styles
from ..exports import burn, html, notes, subtitles
from ..pipeline import Ctx

ALL = ["html", "md", "srt", "ass", "video"]


def run(ctx: Ctx) -> None:
    lesson = ctx.lesson
    c = lesson.content_for_export()    # the learner's own translations win
    out = lesson.exports_dir
    out.mkdir(parents=True, exist_ok=True)
    want = set(ctx.only_exports or ALL)
    burn_video = ctx.burn if ctx.burn is not None else ctx.cfg.export.burn
    if not burn_video and not ctx.only_exports:
        want.discard("video")
    view = lesson.glossary_view()
    style = subtitle_styles.resolve(ctx.cfg, lesson.course, lesson.dir)
    written = []

    if "ass" in want or "video" in want:
        subtitles.write_ass(c, out / "subtitles.ass", ctx.cfg.export.style, style)
        written.append("subtitles.ass")
    if "srt" in want:
        subtitles.write_srt(c, out / "subtitles.bilingual.srt", "bilingual")
        subtitles.write_srt(c, out / "subtitles.zh.srt", "target")
        subtitles.write_srt(c, out / "subtitles.en.srt", "source")
        written += ["subtitles.bilingual.srt", "subtitles.zh.srt", "subtitles.en.srt"]
    if "md" in want:
        notes.write_notes(c, view, out / "notes.md", lesson.course, lesson.name, lesson.dir, lesson.learner.marks)
        written.append("notes.md")
    if "html" in want:
        html.write_html(c, view, out / "lesson.html", lesson.dir, lesson.course, style, lesson.learner.marks)
        written.append("lesson.html")
    if "video" in want:
        speed = ctx.speed if ctx.speed is not None else ctx.cfg.export.speed
        name = "video.subtitled.mp4" if abs(speed - 1) < 1e-3 else f"video.subtitled.{speed:g}x.mp4"
        ctx.log(f"Burning subtitles into {name} (style: {style.name}) …")
        burn.burn(lesson.path(c.media.video_file), out / "subtitles.ass", out / name, speed,
                  ctx.cfg.export.video_bitrate)
        subtitle_styles.record_burn(lesson.dir, style)
        written.append(name)
    ctx.log("Exports: " + ", ".join(written))
    ctx.log(f"[bold green]Open:[/] {out / 'lesson.html'}")
