"""User configuration: ~/.config/lectern/config.toml, overridable by environment variables."""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

CONFIG_PATH = Path(os.environ.get("LECTERN_CONFIG", "~/.config/lectern/config.toml")).expanduser()

DEFAULT_CONFIG = """\
# Lectern configuration. Environment variables override these values.

# Where Courses and Lessons are stored.
workspace = "~/Lectern"

source_language = "English"
target_language = "Simplified Chinese"

# Browser to borrow cookies from for sites that need login for HD (e.g. "chrome", "safari"); "" = none.
cookies_from_browser = ""

[llm]
# Any OpenAI-compatible endpoint. Defaults to DeepSeek.
base_url = "https://api.deepseek.com"
api_key_env = "DEEPSEEK_API_KEY"   # name of the env var holding the key
model = "deepseek-chat"            # used for correction, terms, translation, chapters
review_model = ""                  # optional different model for the review pass ("" = same as model)
concurrency = 4

[asr]
# Model run through mlx-audio on Apple Silicon.
model = "mlx-community/cohere-transcribe-2.0-8bit"
prefer_human_captions = true

[export]
burn = true          # produce a video with burned-in bilingual subtitles
speed = 1.0          # playback speed of the burned video (e.g. 0.85)
video_bitrate = "auto"   # "auto" = 1.3x the source bitrate, or e.g. "4000k"
style = ""           # path to a custom .ass style file ("" = built-in preset)
"""


@dataclass
class LLMConfig:
    base_url: str = "https://api.deepseek.com"
    api_key_env: str = "DEEPSEEK_API_KEY"
    model: str = "deepseek-chat"
    review_model: str = ""
    concurrency: int = 4

    @property
    def api_key(self) -> str | None:
        return os.environ.get("LECTERN_LLM_API_KEY") or os.environ.get(self.api_key_env)


@dataclass
class ASRConfig:
    model: str = "mlx-community/cohere-transcribe-2.0-8bit"
    prefer_human_captions: bool = True


@dataclass
class ExportConfig:
    burn: bool = True
    speed: float = 1.0
    video_bitrate: str = "auto"
    style: str = ""


@dataclass
class Config:
    workspace: Path = field(default_factory=lambda: Path("~/Lectern").expanduser())
    source_language: str = "English"
    target_language: str = "Simplified Chinese"
    cookies_from_browser: str = ""
    llm: LLMConfig = field(default_factory=LLMConfig)
    asr: ASRConfig = field(default_factory=ASRConfig)
    export: ExportConfig = field(default_factory=ExportConfig)


def _apply(obj, values: dict) -> None:
    for key, value in values.items():
        if hasattr(obj, key) and not isinstance(value, dict):
            setattr(obj, key, value)


def load_config(path: Path = CONFIG_PATH) -> Config:
    cfg = Config()
    if path.exists():
        data = tomllib.loads(path.read_text(encoding="utf-8"))
        _apply(cfg, data)
        _apply(cfg.llm, data.get("llm", {}))
        _apply(cfg.asr, data.get("asr", {}))
        _apply(cfg.export, data.get("export", {}))
    env = os.environ
    if "LECTERN_WORKSPACE" in env:
        cfg.workspace = env["LECTERN_WORKSPACE"]
    if "LECTERN_LLM_BASE_URL" in env:
        cfg.llm.base_url = env["LECTERN_LLM_BASE_URL"]
    if "LECTERN_LLM_MODEL" in env:
        cfg.llm.model = env["LECTERN_LLM_MODEL"]
    if "LECTERN_ASR_MODEL" in env:
        cfg.asr.model = env["LECTERN_ASR_MODEL"]
    cfg.workspace = Path(cfg.workspace).expanduser()
    return cfg


def write_default_config(path: Path = CONFIG_PATH) -> bool:
    """Create the config file if missing. Returns True if it was created."""
    if path.exists():
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(DEFAULT_CONFIG, encoding="utf-8")
    return True
