"""Media helpers: download with yt-dlp, probe and convert with ffmpeg."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path


class MediaError(RuntimeError):
    pass


def require_tool(name: str) -> str:
    path = shutil.which(name)
    if not path:
        raise MediaError(f"`{name}` not found. Install it with: brew install {name}")
    return path


def probe(path: Path) -> dict:
    require_tool("ffprobe")
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)],
        capture_output=True, text=True, check=True,
    ).stdout
    data = json.loads(out)
    video = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), {})
    return {
        "duration": float(data.get("format", {}).get("duration", 0) or 0),
        "width": int(video.get("width", 0) or 0),
        "height": int(video.get("height", 0) or 0),
    }


def extract_audio(video: Path, wav: Path) -> None:
    require_tool("ffmpeg")
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", str(video), "-vn", "-ar", "16000", "-ac", "1",
         "-c:a", "pcm_s16le", str(wav)],
        check=True,
    )


def is_url(s: str) -> bool:
    return bool(re.match(r"^https?://", s))


def download(url: str, dest: Path, source_lang: str = "en", cookies_from_browser: str = "") -> dict:
    """Download video + metadata + *human* captions (never auto-generated). Returns info dict."""
    import yt_dlp

    dest.mkdir(parents=True, exist_ok=True)
    lang = source_lang.lower()[:2]
    opts = {
        "format": "bv*[height<=1080]+ba/b[height<=1080]/bv*+ba/b",
        "merge_output_format": "mp4",
        "outtmpl": str(dest / "video.%(ext)s"),
        "writesubtitles": True,
        "writeautomaticsub": False,
        "subtitleslangs": [f"{lang}.*", lang],
        "subtitlesformat": "vtt/best",
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
    }
    if cookies_from_browser:
        opts["cookiesfrombrowser"] = (cookies_from_browser,)
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)
    info = info or {}
    video = next((p for p in dest.glob("video.*") if p.suffix in (".mp4", ".mkv", ".webm")), None)
    if video is None:
        raise MediaError(f"yt-dlp did not produce a video file for {url}")
    captions = sorted(dest.glob("video.*.vtt"))
    return {
        "video": video,
        "captions": captions[0] if captions else None,
        "title": info.get("title", "") or "",
        "description": info.get("description", "") or "",
        "channel": info.get("channel") or info.get("uploader") or "",
        "url": info.get("webpage_url", url),
    }


# ---------- WebVTT ----------
_TS = r"(\d+:)?\d{1,2}:\d{2}[.,]\d{3}"


def _ts(s: str) -> float:
    parts = s.replace(",", ".").split(":")
    parts = [float(p) for p in parts]
    while len(parts) < 3:
        parts.insert(0, 0.0)
    h, m, sec = parts
    return h * 3600 + m * 60 + sec


def is_auto_caption(path: Path) -> bool:
    """YouTube auto-captions carry inline per-word timestamps (<00:00:03.919><c> word</c>)."""
    return bool(re.search(r"<\d{2}:\d{2}:\d{2}\.\d{3}><c>", path.read_text(encoding="utf-8", errors="ignore")))


def parse_vtt(path: Path) -> list[tuple[float, float, str]]:
    text = path.read_text(encoding="utf-8", errors="replace")
    cues = []
    for block in re.split(r"\n\s*\n", text):
        lines = [l for l in block.strip().splitlines() if l.strip()]
        for i, line in enumerate(lines):
            m = re.match(rf"\s*({_TS})\s*-->\s*({_TS})", line)
            if m:
                body = " ".join(lines[i + 1:])
                body = re.sub(r"<[^>]+>", "", body)           # inline tags
                body = re.sub(r"\[(music|applause|laughter)[^\]]*\]", "", body, flags=re.I)
                body = re.sub(r"\s+", " ", body).strip()
                if body:
                    cues.append((_ts(m.group(1)), _ts(m.group(3)), body))
                break
    # drop exact consecutive duplicates (rolling captions)
    deduped = []
    for c in cues:
        if deduped and deduped[-1][2] == c[2]:
            deduped[-1] = (deduped[-1][0], c[1], c[2])
        else:
            deduped.append(c)
    return deduped
