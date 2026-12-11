"""Slide keyframes: find the moments the lecture's visuals change, keep one still per Slide, read its text.

Works on a talking head beside the slides as well as on full-screen slides: pixels that move all the time
(the speaker) are ignored, and a new Slide is only taken once the picture has settled, so build animations
and the speaker's gestures don't produce frames. Text comes from Apple's on-device OCR (Vision)."""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .model import Slide

SAMPLE_FPS = 2
SAMPLE_W, SAMPLE_H = 96, 54
QUIET_SHARE = 60          # percentile: the quietest 60% of pixels are where slides live ...
QUIET_MAX = 6.0           # ... unless the speaker fills more than 40%: never count a pixel this busy as quiet
PIXEL_DELTA = 12          # grey levels for a pixel to count as changed
STILL = 0.03              # share of quiet pixels changing between samples below which the picture is still
STILL_SAMPLES = 3         # ... for this many samples (1.5 s) before a still is taken
NEW_SLIDE = 0.06          # share of quiet pixels that must differ from the last still to count as new
BOILERPLATE = 0.4         # a line on at least this share of stills is a logo/watermark, not slide text
SAME_SLIDE = 0.7          # line overlap at which neighbouring stills are one Slide (bullets appearing)
MIN_CONFIDENCE = 0.5


@dataclass
class Still:
    start: float              # when the picture changed to this
    at: float                 # when to grab the frame (middle of the still run)
    lines: list[str]


def sample(video: Path) -> np.ndarray:
    """Small greyscale frames at SAMPLE_FPS: shape (n, SAMPLE_H, SAMPLE_W)."""
    raw = subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-i", str(video), "-an", "-vf",
         f"fps={SAMPLE_FPS},scale={SAMPLE_W}:{SAMPLE_H}:flags=area,format=gray", "-f", "rawvideo", "-"],
        capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, SAMPLE_H, SAMPLE_W).astype(np.float32)


def find_stills(frames: np.ndarray, fps: float = SAMPLE_FPS) -> list[tuple[float, float]]:
    """(start, at) of each settled picture that differs from the previous one, in seconds."""
    if len(frames) < 2:
        return []
    diff = np.abs(np.diff(frames, axis=0))
    activity = diff.mean(0)
    quiet = activity <= min(float(np.percentile(activity, QUIET_SHARE)), QUIET_MAX)
    if quiet.mean() < 0.05:           # everything moves (a handheld camera): no slides to find
        return []
    change = np.r_[1.0, (diff[:, quiet] > PIXEL_DELTA).mean(1)]
    out, last, i, n = [], None, 0, len(frames)
    while i < n:
        if change[i] >= STILL:
            i += 1
            continue
        j = i
        while j + 1 < n and change[j + 1] < STILL:
            j += 1
        if j - i + 1 >= STILL_SAMPLES:
            mid = (i + j) // 2
            if last is None or (np.abs(frames[mid] - last)[quiet] > PIXEL_DELTA).mean() > NEW_SLIDE:
                out.append((max(0.0, (i - 1) / fps), mid / fps))
                last = frames[mid]
        i = j + 1
    return out


def grab(video: Path, at: float, path: Path, width: int = 1280) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", f"{at:.2f}", "-i", str(video), "-frames:v", "1",
                    "-vf", f"scale='min({width},iw)':-2", "-q:v", "4", str(path)], check=True)


def ocr_available() -> bool:
    try:
        import Vision  # noqa: F401
        return True
    except ImportError:
        return False


def ocr(path: Path) -> list[str]:
    """Text lines on an image, top to bottom, via Apple Vision (on-device)."""
    import Vision
    from Foundation import NSURL

    handler = Vision.VNImageRequestHandler.alloc().initWithURL_options_(NSURL.fileURLWithPath_(str(path)), None)
    req = Vision.VNRecognizeTextRequest.alloc().init()
    req.setRecognitionLevel_(Vision.VNRequestTextRecognitionLevelAccurate)
    req.setUsesLanguageCorrection_(True)
    ok, _ = handler.performRequests_error_([req], None)
    if not ok:
        return []
    found = []
    for obs in req.results() or []:
        cand = obs.topCandidates_(1)
        if cand and cand[0].confidence() >= MIN_CONFIDENCE:
            box = obs.boundingBox()
            found.append((-(box.origin.y + box.size.height), box.origin.x, cand[0].string().strip()))
    return [t for _, _, t in sorted(found) if t]


def _key(line: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", line.lower())


def build_slides(stills: list[Still], duration: float) -> list[Slide]:
    """Turn stills into Slides: drop logo/watermark lines and stills without slide text (the speaker alone),
    and merge neighbouring stills that are the same slide with more bullets shown."""
    if not stills:
        return []
    counts: dict[str, int] = {}
    for s in stills:
        for k in {_key(l) for l in s.lines}:
            counts[k] = counts.get(k, 0) + 1
    boiler = {k for k, c in counts.items() if len(stills) >= 5 and c / len(stills) >= BOILERPLATE}

    def text(s: Still) -> list[str]:
        return [l for l in s.lines if len(_key(l)) >= 3 and _key(l) not in boiler]

    bounds = [s.start for s in stills[1:]] + [duration]
    slides: list[tuple[Slide, set[str]]] = []
    for s, end in zip(stills, bounds):
        lines = text(s)
        words = sum(len(l.split()) for l in lines)
        if words < 2:
            continue
        keys = {_key(l) for l in lines}
        if slides:
            prev, pkeys = slides[-1]
            touching = abs(prev.end - s.start) < 0.01
            if touching and len(keys & pkeys) / min(len(keys), len(pkeys)) >= SAME_SLIDE:
                fuller = len(keys) >= len(pkeys)
                slides[-1] = (Slide(prev.start, end, s.at if fuller else prev.at, "",
                                    lines if fuller else prev.text), keys | pkeys)
                continue
        slides.append((Slide(s.start, end, s.at, "", lines), keys))
    return [sl for sl, _ in slides]


def text_between(slides: list[Slide], start: float, end: float) -> list[str]:
    """Unique slide lines shown in [start, end]."""
    seen, out = set(), []
    for sl in slides:
        if sl.end < start or sl.start > end:
            continue
        for line in sl.text:
            k = _key(line)
            if k not in seen:
                seen.add(k)
                out.append(line)
    return out


def slide_block(slides: list[Slide], start: float, end: float, heading: str, limit: int = 4000) -> str:
    """A prompt section with the slide text shown in [start, end], or "" when there is none (so prompts for
    Lessons without slides, and their cache keys, stay as they were)."""
    lines = text_between(slides, start, end)
    if not lines:
        return ""
    body = "\n".join(lines)
    return f"\n\n{heading}:\n{body[:limit]}"
