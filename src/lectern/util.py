"""Small helpers shared by Stages."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Callable, Iterable, TypeVar

from rich.progress import BarColumn, MofNCompleteColumn, Progress, TextColumn, TimeElapsedColumn

T = TypeVar("T")
R = TypeVar("R")


def batched(items: list[T], size: int) -> list[list[T]]:
    return [items[i:i + size] for i in range(0, len(items), size)]


def parallel_map(fn: Callable[[T], R], items: Iterable[T], *, workers: int, desc: str, console=None) -> list[R]:
    """Run fn over items concurrently, keep input order, show a progress bar. Exceptions propagate."""
    items = list(items)
    results: list = [None] * len(items)
    with Progress(TextColumn(desc), BarColumn(), MofNCompleteColumn(), TimeElapsedColumn(),
                  console=console, transient=True) as progress:
        task = progress.add_task(desc, total=len(items))
        with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
            futures = {pool.submit(fn, item): i for i, item in enumerate(items)}
            for fut in as_completed(futures):
                results[futures[fut]] = fut.result()
                progress.advance(task)
    return results


def fmt_time(seconds: float, ms: bool = False) -> str:
    seconds = max(0.0, seconds)
    h, rem = divmod(int(seconds), 3600)
    m, s = divmod(rem, 60)
    base = f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"
    return base


def numbered(sentences, with_time: bool = False) -> str:
    if with_time:
        return "\n".join(f"[{s.id}] ({fmt_time(s.start)}) {s.source}" for s in sentences)
    return "\n".join(f"[{s.id}] {s.source}" for s in sentences)
