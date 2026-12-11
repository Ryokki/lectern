"""slides: keep one still per slide shown in the video, with its text (feeds terms, correct and the study page)."""

from __future__ import annotations

import time

from .. import slides as S
from ..pipeline import Ctx
from ..util import parallel_map

DIR = "media/slides"


def run(ctx: Ctx) -> None:
    c, lesson = ctx.c, ctx.lesson
    folder = lesson.path(DIR)
    for old in folder.glob("*.jpg") if folder.is_dir() else []:
        old.unlink()                      # stills from an earlier run of this Stage
    c.slides = []
    if not c.media.width:
        ctx.log("No video track: no slides")
        return
    if not S.ocr_available():
        ctx.log("[yellow]Slide text recognition needs macOS (Apple Vision): skipping slides[/]")
        return

    video = lesson.path(c.media.video_file)
    t0 = time.time()
    ctx.log("Looking for slide changes …")
    found = S.find_stills(S.sample(video))

    def read(item):
        i, (start, at) = item
        path = folder / f"{i:03d}.jpg"
        S.grab(video, at, path)
        return S.Still(start, at, S.ocr(path))

    stills = parallel_map(read, list(enumerate(found)), workers=4, desc="Reading slides", console=ctx.console)
    c.slides = S.build_slides(stills, c.media.duration)
    keep = set()
    for sl in c.slides:
        i = next(k for k, s in enumerate(stills) if s.at == sl.at)
        sl.image = f"{DIR}/{i:03d}.jpg"
        keep.add(lesson.path(sl.image))
    for p in folder.glob("*.jpg"):
        if p not in keep:
            p.unlink()
    ctx.log(f"{len(c.slides)} slides from {len(stills)} stills ({time.time() - t0:.0f}s)")
