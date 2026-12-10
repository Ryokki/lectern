"""Burned-in video Export (ffmpeg + libass, VideoToolbox H.264)."""

from __future__ import annotations

import subprocess
from pathlib import Path

from ..media import require_tool


def auto_bitrate(video: Path) -> str:
    """1.3x the source video bitrate (re-encoding loses a little), clamped to 1-8 Mbit/s."""
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                            "stream=bit_rate:format=bit_rate", "-of", "default=nw=1:nk=1", str(video)],
                           capture_output=True, text=True, check=True)
        src = next(int(x) for x in r.stdout.split() if x.isdigit())
    except (subprocess.CalledProcessError, StopIteration, FileNotFoundError):
        return "4000k"
    return f"{min(max(int(src * 1.3 / 1000), 1000), 8000)}k"


def burn(video: Path, ass: Path, out: Path, speed: float = 1.0, bitrate: str = "auto") -> None:
    require_tool("ffmpeg")
    if bitrate == "auto":
        bitrate = auto_bitrate(video)
    # run inside the exports dir so the ass filter gets a plain relative path (no escaping issues)
    vf = f"ass={ass.name}"
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(video.resolve())]
    if abs(speed - 1.0) > 1e-3:
        vf += f",setpts=PTS/{speed}"
        cmd += ["-vf", vf, "-af", f"atempo={speed}", "-c:a", "aac", "-b:a", "160k"]
    else:
        cmd += ["-vf", vf, "-c:a", "copy"]
    cmd += ["-c:v", "h264_videotoolbox", "-b:v", bitrate, "-movflags", "+faststart", out.name]
    subprocess.run(cmd, cwd=ass.parent, check=True)
