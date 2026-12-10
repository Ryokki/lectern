"""fetch: get the media (URL via yt-dlp, or a local file), metadata and human captions."""

from __future__ import annotations

import shutil
from pathlib import Path

from .. import media
from ..pipeline import Ctx


def run(ctx: Ctx) -> None:
    lesson, m = ctx.lesson, ctx.c.media
    src = ctx.source or m.url or m.video_file
    if not src:
        raise ValueError("Nothing to fetch: give a URL or a video file")
    ctx.c.source_language = ctx.cfg.source_language
    ctx.c.target_language = ctx.cfg.target_language

    if media.is_url(src):
        ctx.log(f"Downloading {src} …")
        info = media.download(src, lesson.media_dir, ctx.cfg.source_language[:2],
                              ctx.cfg.cookies_from_browser)
        video = info["video"]
        m.title, m.description, m.channel, m.url = info["title"], info["description"], info["channel"], info["url"]
        caps = info["captions"]
        if caps and media.is_auto_caption(caps):
            ctx.log("Ignoring captions that look auto-generated; using speech recognition")
            caps = None
        m.captions_file = str(caps.relative_to(lesson.dir)) if caps else ""
        if m.captions_file:
            ctx.log(f"Found human captions: {m.captions_file}")
    else:
        path = Path(src).expanduser().resolve()
        if not path.exists():
            raise FileNotFoundError(path)
        video = lesson.media_dir / ("video" + path.suffix.lower())
        if not video.exists():
            try:
                video.hardlink_to(path)
            except OSError:
                shutil.copy2(path, video)
        generic = path.stem.lower() in {"video", "audio", "movie", "output", "input", "lecture"}
        m.title = m.title or (path.parent.name if generic else path.stem)
        m.url = ""
        sidecar = next((p for p in (path.with_suffix(".en.vtt"), path.with_suffix(".vtt")) if p.exists()), None)
        if sidecar and media.is_auto_caption(sidecar):
            ctx.log(f"Ignoring {sidecar.name}: it looks like auto-generated captions; using speech recognition")
        elif sidecar:
            shutil.copy2(sidecar, lesson.media_dir / "video.en.vtt")
            m.captions_file = "media/video.en.vtt"

    m.video_file = str(video.relative_to(lesson.dir))
    info = media.probe(video)
    m.duration, m.width, m.height = info["duration"], info["width"], info["height"]
    wav = lesson.media_dir / "audio.wav"
    ctx.log("Extracting audio …")
    media.extract_audio(video, wav)
    m.audio_file = str(wav.relative_to(lesson.dir))
    ctx.log(f"[green]{m.title}[/] ({m.duration/60:.1f} min, {m.width}x{m.height})")
