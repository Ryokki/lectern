"""Command line interface: `lectern run | export | terms | doctor`."""

from __future__ import annotations

import shutil
import subprocess
from collections import Counter
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console

from . import config as config_mod
from .pipeline import STAGE_NAMES, Ctx, Paused
from .pipeline import run as run_pipeline
from .workspace import resolve_target, Lesson, slugify

app = typer.Typer(add_completion=False,
                  help="Turn foreign-language technical lecture videos into accurate bilingual study material. "
                       "Run `lectern` with no command to open the workbench.")
console = Console()


@app.callback(invoke_without_command=True)
def main(ctx: typer.Context):
    """Without a command: open the workbench in the browser."""
    if ctx.invoked_subcommand is None:
        serve(port=8765, no_browser=False)


@app.command()
def serve(port: int = typer.Option(8765, "--port", "-p", help="Port to listen on (localhost only)"),
          no_browser: bool = typer.Option(False, "--no-browser", help="Don't open the browser")):
    """Open the workbench: course library, add videos, study, review flagged sentences, edit glossaries."""
    from .server.app import serve as run_server
    run_server(config_mod.load_config(), port=port, open_browser=not no_browser)

FLAG_LABELS = {
    "corrected": "recognition corrected",
    "low_confidence": "low recognition confidence",
    "rewritten": "translation rewritten in review",
    "term_mismatch": "Glossary term not followed",
    "too_fast": "reading speed high",
    "too_long": "screen text long",
}


def _summary(lesson: Lesson) -> None:
    counts = Counter(f for s in lesson.content.sentences for f in s.flags)
    if counts:
        console.print("[bold]Worth a look[/] (highlighted in lesson.html / notes.md):")
        for flag, n in counts.most_common():
            console.print(f"  {n:>4}  {FLAG_LABELS.get(flag, flag)}")


def _resolve(target: str, cfg, course: Optional[str], name: Optional[str]) -> tuple[Lesson, str]:
    try:
        return resolve_target(target, cfg.workspace, course, name)
    except ValueError as e:
        raise typer.BadParameter(str(e))


@app.command()
def run(
    target: str = typer.Argument(..., help="Video URL, local video file, or an existing Lesson directory"),
    course: Optional[str] = typer.Option(None, "--course", "-c", help="Course this Lesson belongs to (shares its Glossary)"),
    name: Optional[str] = typer.Option(None, "--name", "-n", help="Lesson name (directory); default from URL/file"),
    from_stage: Optional[str] = typer.Option(None, "--from", help=f"Re-run from this stage: {', '.join(STAGE_NAMES)}"),
    until: Optional[str] = typer.Option(None, "--until", help="Stop after this stage"),
    review: bool = typer.Option(False, "--review", help="Pause after term extraction to review the Glossary"),
    burn: Optional[bool] = typer.Option(None, "--burn/--no-burn", help="Produce the burned-in subtitle video"),
    speed: Optional[float] = typer.Option(None, "--speed", help="Playback speed of the burned video, e.g. 0.85"),
):
    """Process a video into a Lesson (fetch → slides → transcribe → terms → correct → translate → chapters → export)."""
    cfg = config_mod.load_config()
    lesson, source = _resolve(target, cfg, course, name)
    console.print(f"Lesson: [bold]{lesson.dir}[/]")
    ctx = Ctx(lesson=lesson, cfg=cfg, console=console, source=source, review=review, burn=burn, speed=speed)
    if source and lesson.stage_done("fetch") and from_stage is None:
        console.print("[dim]Lesson already exists; continuing where it stopped (use --from to redo stages).[/]")
    try:
        run_pipeline(ctx, from_stage=from_stage, until=until)
    except Paused:
        raise typer.Exit(0)
    except KeyboardInterrupt:
        lesson.save()
        console.print("\n[yellow]Interrupted. Progress is kept; run the same command to continue.[/]")
        raise typer.Exit(130)
    except Exception as e:
        lesson.save()
        console.print(f"[red]Failed:[/] {e}")
        console.print(f"Progress is kept. Fix the problem and run: lectern run {lesson.dir}")
        raise typer.Exit(1)
    _summary(lesson)


@app.command()
def export(
    lesson_dir: Path = typer.Argument(..., help="Lesson directory"),
    only: Optional[str] = typer.Option(None, "--only", help="Comma list: html,md,srt,ass,video"),
    speed: Optional[float] = typer.Option(None, "--speed"),
):
    """Re-generate Exports from a Lesson (e.g. after editing the Glossary)."""
    cfg = config_mod.load_config()
    lesson = Lesson.open(lesson_dir, cfg.workspace)
    from .stages import export as export_stage
    ctx = Ctx(lesson=lesson, cfg=cfg, console=console, speed=speed,
              only_exports=set(only.split(",")) if only else set())
    export_stage.run(ctx)


@app.command()
def terms(course: Optional[str] = typer.Argument(None, help="Course name; omit for the global Glossary"),
          edit: bool = typer.Option(False, "--edit", help="Open the Glossary in $EDITOR")):
    """Show (or edit) a Glossary."""
    cfg = config_mod.load_config()
    path = (cfg.workspace / slugify(course) / "glossary.yaml") if course else (cfg.workspace / "glossary.yaml")
    if edit:
        import os
        subprocess.run([os.environ.get("EDITOR", "open"), str(path)])
        return
    if not path.exists():
        console.print(f"No Glossary yet at {path}")
        return
    from .glossary import Glossary
    g = Glossary.load(path)
    console.print(f"[bold]{path}[/] ({len(g)} terms)")
    for t in sorted(g.terms.values(), key=lambda t: (t.status != "confirmed", t.key)):
        mark = "✓" if t.status == "confirmed" else "·"
        render = "(keep English)" if t.keep_source else t.target
        warn = f"  [yellow]{t.conflict}[/]" if t.conflict else ""
        console.print(f" {mark} {t.source} → {render}{warn}")


@app.command()
def doctor():
    """Check that everything needed is installed and configured."""
    import platform
    ok = True

    def line(good: bool, msg: str, fix: str = ""):
        nonlocal ok
        ok &= good
        console.print(("[green]✓[/] " if good else "[red]✗[/] ") + msg + (f"  → {fix}" if fix and not good else ""))

    created = config_mod.write_default_config()
    cfg = config_mod.load_config()
    line(True, f"config: {config_mod.CONFIG_PATH}" + (" (created)" if created else ""))
    line(platform.system() == "Darwin" and platform.machine() == "arm64", "macOS on Apple Silicon",
         "Lectern v1 needs an Apple Silicon Mac (MLX)")
    for tool in ("ffmpeg", "ffprobe"):
        line(bool(shutil.which(tool)), tool, "brew install ffmpeg")
    if shutil.which("ffmpeg"):
        filters = subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True).stdout
        line(" ass " in filters, "ffmpeg has libass (for burned-in subtitles)", "brew reinstall ffmpeg")
    from .media import js_runtimes
    rts = js_runtimes()
    line(bool(rts), "JavaScript runtime for YouTube downloads" + (f" ({', '.join(k + (':' + v['path'] if v.get('path') else '') for k, v in rts.items())})" if rts else ""),
         "brew install deno")
    line(bool(cfg.llm.api_key), f"LLM API key (${cfg.llm.api_key_env}) for {cfg.llm.base_url}",
         f"export {cfg.llm.api_key_env}=...")
    try:
        import mlx_audio  # noqa: F401
        line(True, f"mlx-audio (ASR model: {cfg.asr.model})")
    except Exception:
        line(False, "mlx-audio", "reinstall lectern-cli on an Apple Silicon Mac")
    line(True, f"workspace: {cfg.workspace}")
    raise typer.Exit(0 if ok else 1)


if __name__ == "__main__":
    app()
