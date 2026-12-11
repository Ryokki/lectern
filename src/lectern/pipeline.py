"""Stage runner: runs Stages in order, skips finished ones, supports --from and --review."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from rich.console import Console

from .config import Config
from .llm import LLM
from .workspace import Lesson


@dataclass
class Ctx:
    lesson: Lesson
    cfg: Config
    console: Console
    source: str = ""                 # URL or local file (fetch only)
    review: bool = False             # pause after terms for Glossary review
    burn: bool | None = None         # override cfg.export.burn
    speed: float | None = None       # override cfg.export.speed
    only_exports: set[str] = field(default_factory=set)
    on_stage: Callable[[str], None] | None = None       # called when a Stage starts (workbench progress)
    should_stop: Callable[[], bool] | None = None       # checked between Stages
    _llm: LLM | None = None

    @property
    def llm(self) -> LLM:
        if self._llm is None:
            self._llm = LLM(self.cfg.llm, cache_dir=self.lesson.cache_dir)
        return self._llm

    @property
    def c(self):
        return self.lesson.content

    def log(self, msg: str) -> None:
        self.console.print(msg)


StageFn = Callable[[Ctx], None]


def stages() -> list[tuple[str, StageFn]]:
    from .stages import chapters, correct, export, fetch, slides, terms, transcribe, translate
    return [
        ("fetch", fetch.run),
        ("slides", slides.run),
        ("transcribe", transcribe.run),
        ("terms", terms.run),
        ("correct", correct.run),
        ("translate", translate.run),
        ("chapters", chapters.run),
        ("export", export.run),
    ]


STAGE_NAMES = ["fetch", "slides", "transcribe", "terms", "correct", "translate", "chapters", "export"]


class Paused(Exception):
    """Raised when the run stops for human review."""


class Stopped(Exception):
    """Raised when a run is stopped between Stages at the user's request."""


def run(ctx: Ctx, from_stage: str | None = None, until: str | None = None) -> None:
    lesson = ctx.lesson
    names = STAGE_NAMES
    if from_stage and from_stage not in names:
        raise ValueError(f"Unknown stage {from_stage!r}; choose from {', '.join(names)}")
    start = names.index(from_stage) if from_stage else len(names)
    for i, (name, fn) in enumerate(stages()):
        forced = i >= start
        if lesson.stage_done(name) and not forced:
            ctx.log(f"[dim]✓ {name} (done)[/]")
        else:
            if ctx.should_stop and ctx.should_stop():
                raise Stopped(f"stopped before {name}")
            if ctx.on_stage:
                ctx.on_stage(name)
            ctx.log(f"[bold cyan]▶ {name}[/]")
            lesson.mark_stage(name, False)
            lesson.save()
            fn(ctx)
            lesson.mark_stage(name, True)
            lesson.save()
        if until and name == until:
            break
    if ctx._llm is not None and ctx._llm.calls:
        llm = ctx._llm
        ctx.log(f"[dim]LLM: {llm.calls} calls, {llm.tokens_in} in / {llm.tokens_out} out tokens[/]")
