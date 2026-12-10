"""Media helpers: download with yt-dlp, probe and convert with ffmpeg."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path


class NeedsLogin(RuntimeError):
    """The site refused an anonymous download (e.g. YouTube's "confirm you're not a bot")."""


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


NODE_MIN = 22          # yt-dlp's minimum for node


def _node_version(path: str) -> int:
    try:
        out = subprocess.run([path, "--version"], capture_output=True, text=True, timeout=5).stdout
        return int(out.strip().lstrip("v").split(".")[0])
    except Exception:
        return 0


def _find_node() -> str | None:
    """A node >= NODE_MIN: the one on PATH, Homebrew's, or the newest installed through nvm."""
    candidates = [shutil.which("node"), "/opt/homebrew/bin/node", "/usr/local/bin/node"]
    nvm = Path("~/.nvm/versions/node").expanduser()
    if nvm.is_dir():
        candidates += [str(p / "bin" / "node") for p in sorted(nvm.iterdir(), reverse=True,
                       key=lambda p: tuple(int(x) for x in re.findall(r"\d+", p.name)))]
    for c in candidates:
        if c and Path(c).exists() and _node_version(c) >= NODE_MIN:
            return c
    return None


def js_runtimes() -> dict[str, dict]:
    """JavaScript runtimes yt-dlp can use to solve YouTube's challenges (by default it only tries deno)."""
    found: dict[str, dict] = {}
    if shutil.which("deno"):
        found["deno"] = {}
    if node := _find_node():
        found["node"] = {"path": node}
    if shutil.which("bun"):
        found["bun"] = {}
    return found


class _YtdlpLog:
    """Keep yt-dlp's warnings so a failure can say *why* (e.g. no JS runtime) instead of a generic error."""

    def __init__(self):
        self.warnings: list[str] = []

    def debug(self, msg: str) -> None:
        pass

    def info(self, msg: str) -> None:
        pass

    def warning(self, msg: str) -> None:
        self.warnings.append(msg.removeprefix("WARNING: ").strip())

    def error(self, msg: str) -> None:
        pass


def download(url: str, dest: Path, source_lang: str = "en", cookies_from_browser: str = "") -> dict:
    """Download video + metadata + *human* captions (never auto-generated). Returns info dict."""
    import yt_dlp

    dest.mkdir(parents=True, exist_ok=True)
    lang = source_lang.lower()[:2]
    opts = {
        # H.264 + AAC first: plays in every browser (Safari on M1/M2 has no AV1) and burns fastest
        "format": ("bv*[height<=1080][vcodec^=avc1]+ba[acodec^=mp4a]/bv*[height<=1080][vcodec^=avc1]+ba"
                   "/bv*[height<=1080]+ba/b[height<=1080]/bv*+ba/b"),
        "merge_output_format": "mp4",
        "outtmpl": str(dest / "video.%(ext)s"),
        "writesubtitles": True,
        "writeautomaticsub": False,
        "subtitleslangs": [f"{lang}.*", lang],
        "subtitlesformat": "vtt/best",
        "noplaylist": True,
        "quiet": True,
        "noprogress": True,
        "js_runtimes": js_runtimes(),
    }
    log = _YtdlpLog()
    opts["logger"] = log
    if cookies_from_browser:
        opts["cookiesfrombrowser"] = (cookies_from_browser,)
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=True)
    except yt_dlp.utils.DownloadError as e:
        msg = str(e)
        if re.search(r"not a bot|Sign in to confirm|--cookies|login required|members-only", msg, re.I):
            hint = (f"已使用 {cookies_from_browser} 的登录状态仍被拒绝：请先在该浏览器里打开并登录 YouTube，再重试。"
                    if cookies_from_browser else
                    "需要借用浏览器的登录状态：在工作台失败提示里选择浏览器后重试，"
                    "或在 ~/.config/lectern/config.toml 设置 cookies_from_browser = \"chrome\"。")
            raise NeedsLogin(f"网站要求登录验证（YouTube：确认你不是机器人）。{hint}") from None
        msg = msg.removeprefix("ERROR: ").strip()
        if "format is not available" in msg and not opts["js_runtimes"]:
            msg += f"\n没有找到可用的 JavaScript 运行时（YouTube 现在需要它才能拿到视频流）：brew install deno，或安装 node {NODE_MIN}+"
        relevant = [w for w in log.warnings if re.search(r"javascript|challenge|n challenge|signature|sabr|po token|cookies", w, re.I)]
        if relevant:
            msg += "\nyt-dlp: " + "\nyt-dlp: ".join(dict.fromkeys(relevant[-3:]))
        raise MediaError(msg) from None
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
