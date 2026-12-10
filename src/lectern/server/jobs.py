"""Job queue for the workbench: one pipeline run at a time (ASR saturates the GPU), others wait in line."""

from __future__ import annotations

import io
import itertools
import queue
import threading
import time
import traceback
from dataclasses import dataclass, field
from pathlib import Path

from rich.console import Console

from ..config import Config
from ..media import NeedsLogin
from ..pipeline import STAGE_NAMES, Ctx, Paused, Stopped
from ..pipeline import run as run_pipeline
from ..workspace import resolve_target

QUEUED, RUNNING, DONE, FAILED, PAUSED, STOPPED = "queued", "running", "done", "failed", "paused", "stopped"
MAX_LOG = 400


@dataclass
class Job:
    id: int
    target: str                      # URL, local file, or Lesson dir
    course: str | None = None
    name: str | None = None
    from_stage: str | None = None
    burn: bool | None = None
    review: bool = False
    status: str = QUEUED
    stage: str = ""
    lesson_dir: str = ""
    error: str = ""
    error_code: str = ""             # "needs_login" when the site wants browser cookies
    log: list[str] = field(default_factory=list)
    created: float = field(default_factory=time.time)
    finished: float = 0.0
    stop_requested: bool = False

    def public(self, with_log: bool = True) -> dict:
        d = {k: getattr(self, k) for k in ("id", "target", "course", "name", "from_stage", "status", "stage",
                                           "lesson_dir", "error", "error_code", "created", "finished")}
        d["stages"] = STAGE_NAMES
        if with_log:
            d["log"] = self.log[-MAX_LOG:]
        return d


class _LogWriter(io.TextIOBase):
    """File-like sink for a rich Console that appends finished lines to a Job's log."""

    def __init__(self, job: Job):
        self.job, self.buf = job, ""

    def write(self, s: str) -> int:
        self.buf += s.replace("\r", "\n")
        *lines, self.buf = self.buf.split("\n")
        for line in lines:
            if line.strip():
                self.job.log.append(line.rstrip())
        del self.job.log[:-MAX_LOG]
        return len(s)


class JobQueue:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.jobs: dict[int, Job] = {}
        self._ids = itertools.count(1)
        self._q: queue.Queue[int] = queue.Queue()
        self._lock = threading.Lock()
        threading.Thread(target=self._worker, name="lectern-jobs", daemon=True).start()

    # ---------- API ----------
    def submit(self, **kw) -> Job:
        with self._lock:
            lesson_dir = self._lesson_dir_for(kw.get("target", ""))
            for j in self.jobs.values():   # don't queue the same Lesson twice
                if j.status in (QUEUED, RUNNING) and lesson_dir and j.lesson_dir == lesson_dir:
                    return j
            job = Job(id=next(self._ids), lesson_dir=lesson_dir, **kw)
            self.jobs[job.id] = job
        self._q.put(job.id)
        return job

    def stop(self, job_id: int) -> Job | None:
        job = self.jobs.get(job_id)
        if job and job.status in (QUEUED, RUNNING):
            job.stop_requested = True
            if job.status == QUEUED:
                job.status, job.finished = STOPPED, time.time()
        return job

    def active_for(self, lesson_dir: str) -> Job | None:
        for j in self.jobs.values():
            if j.lesson_dir == lesson_dir and j.status in (QUEUED, RUNNING):
                return j
        return None

    def latest_for(self, lesson_dir: str) -> Job | None:
        js = [j for j in self.jobs.values() if j.lesson_dir == lesson_dir]
        return max(js, key=lambda j: j.id) if js else None

    def listing(self) -> list[dict]:
        return [j.public(with_log=False) for j in sorted(self.jobs.values(), key=lambda j: -j.id)]

    # ---------- worker ----------
    def _lesson_dir_for(self, target: str) -> str:
        p = Path(target).expanduser()
        return str(p.resolve()) if p.is_dir() and (p / "content.json").exists() else ""

    def _worker(self) -> None:
        while True:
            job = self.jobs[self._q.get()]
            if job.status != QUEUED:
                continue
            job.status = RUNNING
            console = Console(file=_LogWriter(job), force_terminal=False, color_system=None, width=110,
                              soft_wrap=True)
            lesson = None
            try:
                lesson, source = resolve_target(job.target, self.cfg.workspace, job.course, job.name)
                job.lesson_dir = str(lesson.dir)
                ctx = Ctx(lesson=lesson, cfg=self.cfg, console=console, source=source, review=job.review,
                          burn=job.burn, on_stage=lambda s: setattr(job, "stage", s),
                          should_stop=lambda: job.stop_requested)
                run_pipeline(ctx, from_stage=job.from_stage)
                job.status, job.stage = DONE, ""
            except Paused:
                job.status = PAUSED
            except Stopped:
                job.status = STOPPED
                console.print("已停止（进度已保存，可随时继续）")
            except NeedsLogin as e:
                job.status, job.error, job.error_code = FAILED, str(e), "needs_login"
                console.print(f"Failed: {job.error}")
            except Exception as e:  # keep the worker alive whatever happens
                job.status, job.error = FAILED, str(e) or e.__class__.__name__
                console.print(f"Failed: {job.error}")
                console.print(traceback.format_exc(limit=3))
            finally:
                if lesson is not None and job.status != DONE:
                    try:
                        lesson.save()          # keep partial progress
                    except Exception:
                        pass
                job.finished = time.time()
