"""The workbench: a local web app over the Lesson files (`lectern` / `lectern serve`)."""

from __future__ import annotations

import io
import re
import shutil
import subprocess
import time
import uuid
from importlib import resources
from pathlib import Path

from fastapi import Body, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, StreamingResponse
from rich.console import Console

from .. import config as config_mod
from .. import explain
from .. import subtitle_styles as styles
from ..config import Config
from ..exports.html import mark_view, render_html
from ..glossary import Glossary
from ..llm import LLM, LLMError
from ..model import CONFIRMED, STUCK_DONE, STUCK_OPEN, Mark, Term
from ..pipeline import STAGE_NAMES, Ctx
from ..stages import export as export_stage
from ..workspace import GENERIC_STEMS, STANDALONE, Lesson
from .jobs import DONE, FAILED, PAUSED, QUEUED, RUNNING, STOPPED, JobQueue

# flags a learner should look at (low_confidence alone is too noisy to list)
REVIEW_FLAGS = ["term_mismatch", "untranslated", "corrected", "rewritten", "too_fast", "too_long"]
GLOBAL = "_global"
BROWSERS = {"", "chrome", "edge", "safari", "firefox", "brave", "chromium", "opera", "vivaldi"}
UPLOADS = "_uploads"
_NAME = re.compile(r"^[\w][\w.\-]*$", re.UNICODE)


def create_app(cfg: Config) -> FastAPI:
    app = FastAPI(title="Lectern", docs_url=None, redoc_url=None)
    jobs = JobQueue(cfg)
    ws: Path = cfg.workspace
    ws.mkdir(parents=True, exist_ok=True)
    summary_cache: dict[str, tuple[float, dict]] = {}

    # ---------- helpers ----------
    def lesson_dir(course: str, lesson: str) -> Path:
        if not (_NAME.match(course) and _NAME.match(lesson)):
            raise HTTPException(400, "bad lesson path")
        d = (ws / course / lesson).resolve()
        if ws.resolve() not in d.parents or not (d / "content.json").exists():
            raise HTTPException(404, "no such lesson")
        return d

    def open_lesson(course: str, lesson: str) -> Lesson:
        return Lesson.open(lesson_dir(course, lesson), ws)

    def glossary_path(gid: str) -> Path:
        if gid == GLOBAL:
            return ws / "glossary.yaml"
        if not _NAME.match(gid) or gid in (STANDALONE, UPLOADS):
            raise HTTPException(400, "bad glossary id")
        return ws / gid / "glossary.yaml"

    def lesson_summary(d: Path) -> dict:
        mtimes = [p.stat().st_mtime for p in (d / "content.json", d / "state.json", d / "learner.json") if p.exists()]
        key, stamp = str(d), max(mtimes)
        hit = summary_cache.get(key)
        if hit and hit[0] == stamp:
            info = dict(hit[1])
        else:
            lesson = Lesson.open(d, ws)
            c = lesson.content
            stages = {n: lesson.stage_done(n) for n in STAGE_NAMES}
            open_flags = sum(1 for s in c.sentences
                             if any(f in REVIEW_FLAGS for f in s.flags) and not lesson.learner.is_reviewed(s))
            info = {
                "course": d.parent.name, "lesson": d.name, "title": d.name if (c.media.title or "").lower() in GENERIC_STEMS | {""} else c.media.title,
                "url": c.media.url, "channel": c.media.channel, "duration": c.media.duration,
                "sentences": len(c.sentences), "stages": stages, "open_flags": open_flags,
                "edits": len(lesson.learner.edits), "theme": c.theme,
                "open_marks": sum(1 for m in lesson.learner.marks if m.stuck == STUCK_OPEN),
                "has_video": bool(c.media.video_file) and (d / c.media.video_file).exists(),
                "exports": sorted(p.name for p in (d / "exports").glob("*") if p.is_file()) if (d / "exports").exists() else [],
                "created": (d / "content.json").stat().st_ctime,
            }
            summary_cache[key] = (stamp, dict(info))
        job = jobs.active_for(str(d)) or jobs.latest_for(str(d))
        if job and job.status in (QUEUED, RUNNING):
            info["status"], info["job"] = job.status, job.id
        elif job and job.status in (FAILED, PAUSED, STOPPED):
            info["status"], info["job"], info["error"], info["error_code"] = job.status, job.id, job.error, job.error_code
        else:
            done = info["stages"]
            info["status"] = "done" if all(done.values()) else ("incomplete" if any(done.values()) else "new")
        info["stage"] = job.stage if job and job.status == RUNNING else ""
        return info

    def all_lessons() -> list[Path]:
        return sorted((p.parent for p in ws.glob("*/*/content.json") if p.parent.parent.name != UPLOADS),
                      key=lambda p: (p.parent.name, p.name))

    # ---------- pages ----------
    @app.get("/", response_class=HTMLResponse)
    def index():
        return resources.files("lectern.assets").joinpath("app.html").read_text(encoding="utf-8")

    @app.get("/lesson/{course}/{lesson}", response_class=HTMLResponse)
    def lesson_page(course: str, lesson: str):
        les = open_lesson(course, lesson)
        if not les.content.sentences:
            raise HTTPException(409, "this lesson has not been transcribed yet")
        return render_html(les.content_for_export(), les.glossary_view(), les.course,
                           video=f"/media/{course}/{lesson}", home=f"/#/lesson/{course}/{lesson}",
                           style=styles.resolve(cfg, les.course, les.dir),
                           styles=[s.to_dict() for s in styles.list_styles()],
                           api=f"/api/lessons/{course}/{lesson}", files=f"/lesson-files/{course}/{lesson}/",
                           marks=les.learner.marks)

    @app.get("/media/{course}/{lesson}")
    def media(course: str, lesson: str):
        les = open_lesson(course, lesson)
        p = les.path(les.content.media.video_file) if les.content.media.video_file else None
        if not p or not p.exists():
            raise HTTPException(404, "video file missing")
        return FileResponse(p)

    @app.get("/lesson-files/{course}/{lesson}/media/slides/{name}")
    def slide_image(course: str, lesson: str, name: str):
        if not re.fullmatch(r"\d{3}\.jpg", name):
            raise HTTPException(400, "bad file name")
        p = lesson_dir(course, lesson) / "media" / "slides" / name
        if not p.is_file():
            raise HTTPException(404, "no such slide")
        return FileResponse(p)

    @app.get("/files/{course}/{lesson}/{name}")
    def export_file(course: str, lesson: str, name: str):
        if not _NAME.match(name):
            raise HTTPException(400, "bad file name")
        p = lesson_dir(course, lesson) / "exports" / name
        if not p.is_file():
            raise HTTPException(404, "no such export")
        return FileResponse(p, filename=name)

    # ---------- library & jobs ----------
    @app.get("/api/library")
    def library():
        courses: dict[str, list[dict]] = {}
        for d in all_lessons():
            try:
                courses.setdefault(d.parent.name, []).append(lesson_summary(d))
            except Exception as e:      # a broken Lesson must not break the library
                courses.setdefault(d.parent.name, []).append(
                    {"course": d.parent.name, "lesson": d.name, "title": d.name, "status": "broken", "error": str(e),
                     "stages": {}, "open_flags": 0, "exports": []})
        for gp in ws.glob("*/glossary.yaml"):        # courses that only have a glossary so far
            if gp.parent.name not in (STANDALONE, UPLOADS):
                courses.setdefault(gp.parent.name, [])
        return {
            "workspace": str(ws),
            "settings": {"cookies_from_browser": cfg.cookies_from_browser, "subtitle_style": cfg.export.subtitle_style},
            "llm": {"model": cfg.llm.model, "review_model": cfg.llm.review_model, "has_key": bool(cfg.llm.api_key)},
            "stages": STAGE_NAMES,
            "courses": [{"id": k, "subtitle_style": styles.course_style_id(ws, k),
                         "lessons": sorted(v, key=lambda x: -x.get("created", 0))}
                        for k, v in sorted(courses.items(), key=lambda kv: (kv[0] == STANDALONE, kv[0]))],
            "jobs": jobs.listing()[:30],
        }

    @app.post("/api/jobs")
    def submit(body: dict = Body(...)):
        target = str(body.get("target") or "").strip()
        course = (str(body.get("course") or "").strip() or None)
        if course in (STANDALONE, GLOBAL, UPLOADS):
            course = None
        if body.get("lesson"):          # re-run an existing Lesson
            c, l = body["lesson"]
            target = str(lesson_dir(c, l))
        if not target:
            raise HTTPException(400, "需要视频链接或文件")
        from_stage = body.get("from_stage") or None
        if from_stage and from_stage not in STAGE_NAMES:
            raise HTTPException(400, f"unknown stage {from_stage}")
        job = jobs.submit(target=target, course=course, name=(str(body.get("name") or "").strip() or None),
                          from_stage=from_stage, burn=body.get("burn"), review=bool(body.get("review")))
        return job.public()

    @app.get("/api/jobs/{job_id}")
    def job(job_id: int):
        j = jobs.jobs.get(job_id)
        if not j:
            raise HTTPException(404, "no such job")
        return j.public()

    @app.post("/api/jobs/{job_id}/stop")
    def stop(job_id: int):
        j = jobs.stop(job_id)
        if not j:
            raise HTTPException(404, "no such job")
        return j.public(with_log=False)

    @app.post("/api/jobs/{job_id}/retry")
    def retry(job_id: int):
        """Run a failed or stopped job again; it continues from whatever the Lesson already has."""
        j = jobs.jobs.get(job_id)
        if not j:
            raise HTTPException(404, "no such job")
        target = j.lesson_dir if j.lesson_dir and (Path(j.lesson_dir) / "content.json").exists() else j.target
        return jobs.submit(target=target, course=j.course, name=j.name, burn=j.burn, review=j.review).public()

    @app.put("/api/settings")
    def settings(body: dict = Body(...)):
        browser = str(body.get("cookies_from_browser", "")).strip().lower()
        if browser not in BROWSERS:
            raise HTTPException(400, f"unsupported browser {browser!r}")
        config_mod.set_top_level("cookies_from_browser", browser)
        cfg.cookies_from_browser = browser        # the job queue shares this Config
        return {"cookies_from_browser": browser}

    @app.post("/api/upload")
    async def upload(request: Request, filename: str):
        name = re.sub(r"[^\w.\-]+", "_", Path(filename).name).strip("._") or "video.mp4"
        d = ws / UPLOADS / time.strftime("%Y%m%d-%H%M%S")
        d.mkdir(parents=True, exist_ok=True)
        dest = d / name
        with dest.open("wb") as f:
            async for chunk in request.stream():
                f.write(chunk)
        if dest.stat().st_size == 0:
            raise HTTPException(400, "empty upload")
        return {"path": str(dest)}

    # ---------- review ----------
    @app.get("/api/lessons/{course}/{lesson}")
    def lesson_detail(course: str, lesson: str):
        les = open_lesson(course, lesson)
        L = les.learner
        info = lesson_summary(les.dir)
        info["sentences"] = [{
            "id": s.id, "start": s.start, "end": s.end, "source": s.source, "target": s.target,
            "flags": s.flags, "source_original": s.source_original, "correction_note": s.correction_note,
            "target_draft": s.target_draft, "review_note": s.review_note,
            "edit": L.edit_for(s), "reviewed": L.reviewed.get(str(s.id)) == s.source,
        } for s in les.content.sentences]
        info["chapters"] = [{"title": c.title, "start": c.start} for c in les.content.chapters]
        info["review_flags"] = REVIEW_FLAGS
        info["subtitle_style"] = style_state(les)
        return info

    def style_state(les: Lesson) -> dict:
        st, src = styles.resolve_with_source(cfg, les.course, les.dir)
        burned = styles.burned_style(les.dir) if any(les.exports_dir.glob("video.subtitled*.mp4")) else None
        return {"chosen": styles.lesson_style_id(les.dir), "id": st.id, "name": st.name, "source": src,
                "course_default": styles.resolve(cfg, les.course).name,
                "has_video": bool(any(les.exports_dir.glob("video.subtitled*.mp4"))),
                "burned": burned and {"name": burned.get("name"), "current": burned.get("fingerprint") == st.fingerprint()}}

    @app.put("/api/lessons/{course}/{lesson}/subtitle-style")
    def set_lesson_style(course: str, lesson: str, body: dict = Body(...)):
        """Pick this Lesson's Style ("" = follow the Course); study page and .ass follow at once."""
        les = open_lesson(course, lesson)
        sid = str(body.get("id") or "")
        if sid and not styles.get_style(sid):
            raise HTTPException(404, "no such style")
        styles.set_lesson_style(les.dir, sid)
        if les.content.sentences and les.stage_done("translate"):
            sink = Console(file=io.StringIO(), force_terminal=False)
            export_stage.run(Ctx(lesson=les, cfg=cfg, console=sink, only_exports={"html", "ass"}))
        return style_state(les)

    @app.put("/api/lessons/{course}/{lesson}/sentences/{sid}")
    def edit_sentence(course: str, lesson: str, sid: int, body: dict = Body(...)):
        les = open_lesson(course, lesson)
        s = next((x for x in les.content.sentences if x.id == sid), None)
        if s is None:
            raise HTTPException(404, "no such sentence")
        key, L = str(sid), les.learner
        if "target" in body:
            t = body["target"]
            if t is None or str(t).strip() == "" or str(t).strip() == s.target:
                L.edits.pop(key, None)                       # back to the machine translation
            else:
                L.edits[key] = {"source": s.source, "target": str(t).strip(), "at": time.strftime("%Y-%m-%d %H:%M:%S")}
        if "reviewed" in body:
            if body["reviewed"]:
                L.reviewed[key] = s.source
            else:
                L.reviewed.pop(key, None)
        les.save_learner()
        return {"id": sid, "edit": L.edit_for(s), "reviewed": L.reviewed.get(key) == s.source}

    # ---------- marks: 没懂 / 笔记 ----------
    def apply_mark(m: Mark, body: dict) -> None:
        now = time.strftime("%Y-%m-%d %H:%M:%S")
        if "stuck" in body:
            v = body["stuck"] or ""
            if v not in ("", STUCK_OPEN, STUCK_DONE):
                raise HTTPException(400, "stuck must be '', 'open' or 'done'")
            m.resolved = now if v == STUCK_DONE else ""
            if not v:
                m.thread = []                                # the explanations belong to the 没懂
            m.stuck = v
        if "note" in body:
            m.note = str(body["note"] or "").strip()

    def saved_mark(les: Lesson, m: Mark) -> dict:
        if m.empty:
            les.learner.marks.remove(m)
            les.save_learner()
            return {"id": m.id, "deleted": True}
        les.save_learner()
        return mark_view(m, les.content_for_export())

    def find_mark(les: Lesson, mid: str) -> Mark:
        m = les.learner.mark(mid)
        if m is None:
            raise HTTPException(404, "no such mark")
        return m

    @app.post("/api/lessons/{course}/{lesson}/marks")
    def add_mark(course: str, lesson: str, body: dict = Body(...)):
        """Mark a Sentence (by id); a Sentence already marked gets its existing mark updated."""
        les = open_lesson(course, lesson)
        S = les.content.sentences
        i = next((k for k, x in enumerate(S) if x.id == body.get("sentence")), None)
        if i is None:
            raise HTTPException(404, "no such sentence")
        m = next((x for x in les.learner.marks if x.place(S)[0] == i), None)
        if m is None:
            s = S[i]
            m = Mark(id=uuid.uuid4().hex[:12], sentence=s.id, start=s.start, end=s.end, source=s.source,
                     created=time.strftime("%Y-%m-%d %H:%M:%S"))
            les.learner.marks.append(m)
        apply_mark(m, body)
        return saved_mark(les, m)

    @app.put("/api/lessons/{course}/{lesson}/marks/{mid}")
    def update_mark(course: str, lesson: str, mid: str, body: dict = Body(...)):
        les = open_lesson(course, lesson)
        m = find_mark(les, mid)
        apply_mark(m, body)
        return saved_mark(les, m)

    @app.delete("/api/lessons/{course}/{lesson}/marks/{mid}")
    def delete_mark(course: str, lesson: str, mid: str):
        les = open_lesson(course, lesson)
        les.learner.marks.remove(find_mark(les, mid))
        les.save_learner()
        return {"id": mid, "deleted": True}

    @app.post("/api/lessons/{course}/{lesson}/marks/{mid}/explain")
    def explain_mark(course: str, lesson: str, mid: str, body: dict = Body(default={})):
        """Stream an explanation for a 没懂 Mark (plain text); once complete it is kept in the mark's thread."""
        les = open_lesson(course, lesson)
        m = find_mark(les, mid)
        content = les.content_for_export()
        at, _ = m.place(content.sentences)
        if at is None:
            raise HTTPException(409, "this sentence is no longer in the transcript")
        try:
            llm = LLM(cfg.llm)
        except LLMError as e:
            raise HTTPException(400, str(e))
        question = str(body.get("question") or "").strip()
        msgs = explain.messages(content, les.glossary_view(), at, m.thread, question)

        def stream():
            parts = []
            try:
                for chunk in llm.stream_text(msgs, thinking="off"):
                    parts.append(chunk)
                    yield chunk
            except LLMError as e:
                yield f"\n\n（讲解失败：{e}）"
                return
            fresh = open_lesson(course, lesson)                # the file may have changed while streaming
            fm = fresh.learner.mark(mid)
            if fm is not None:
                fm.thread.append({"q": question, "a": "".join(parts), "model": cfg.llm.model,
                                  "at": time.strftime("%Y-%m-%d %H:%M:%S")})
                fresh.save_learner()
        return StreamingResponse(stream(), media_type="text/plain; charset=utf-8")

    @app.post("/api/lessons/{course}/{lesson}/export")
    def reexport(course: str, lesson: str):
        """Regenerate the quick exports (html, md, srt, ass) so learner edits show up; the video needs a job."""
        les = open_lesson(course, lesson)
        sink = Console(file=io.StringIO(), force_terminal=False)
        export_stage.run(Ctx(lesson=les, cfg=cfg, console=sink, only_exports={"html", "md", "srt", "ass"}))
        return {"ok": True}

    # ---------- Subtitle Styles ----------
    def style_users(sid: str) -> list[Path]:
        """Finished Lessons whose subtitles are drawn with this Style."""
        return [d for d in all_lessons() if (d / "exports").is_dir()
                and styles.resolve(cfg, None if d.parent.name == STANDALONE else d.parent.name, d).id == sid]

    def restyle(dirs: list[Path], burn: bool) -> dict:
        """Rewrite .ass + study page now; queue a re-burn for Lessons that have a burned video (if asked)."""
        queued = []
        for d in dirs:
            les = Lesson.open(d, ws)
            if not les.content.sentences:
                continue
            sink = Console(file=io.StringIO(), force_terminal=False)
            export_stage.run(Ctx(lesson=les, cfg=cfg, console=sink, only_exports={"html", "ass"}))
            if burn and any((d / "exports").glob("video.subtitled*.mp4")):
                queued.append(jobs.submit(target=str(d), from_stage="export", burn=True).id)
        return {"updated": len(dirs), "queued": queued}

    def style_out(s: styles.SubtitleStyle) -> dict:
        return s.to_dict() | {"lessons": [f"{d.parent.name}/{d.name}" for d in style_users(s.id)]}

    @app.get("/api/subtitle-styles")
    def list_styles():
        return {"default": cfg.export.subtitle_style or styles.DEFAULT_ID,
                "styles": [style_out(s) for s in styles.list_styles()]}

    @app.get("/api/fonts")
    def fonts():
        exe = shutil.which("fc-list")
        if not exe:
            return {"fonts": []}
        out = subprocess.run([exe, ":", "family"], capture_output=True, text=True, timeout=20).stdout
        names = {ln.split(",")[0].strip() for ln in out.splitlines()}
        return {"fonts": sorted(n for n in names if n and not n.startswith("."))}

    def body_style(body: dict, sid: str = "") -> styles.SubtitleStyle:
        try:
            s = styles.SubtitleStyle.from_dict(body)
        except (TypeError, ValueError) as e:
            raise HTTPException(400, f"invalid style: {e}") from e
        s.id = sid
        return s

    @app.post("/api/subtitle-styles")
    def create_style(body: dict = Body(...)):
        return style_out(styles.save_style(body_style(body)))

    @app.put("/api/subtitle-styles/{sid}")
    def update_style(sid: str, body: dict = Body(...)):
        if sid in styles.BUILTIN_IDS:
            raise HTTPException(400, "built-in styles can't be edited; duplicate it")
        if not styles.get_style(sid):
            raise HTTPException(404, "no such style")
        return style_out(styles.save_style(body_style(body, sid)))

    @app.delete("/api/subtitle-styles/{sid}")
    def remove_style(sid: str):
        if sid in styles.BUILTIN_IDS:
            raise HTTPException(400, "built-in styles can't be deleted")
        users = style_users(sid)
        styles.delete_style(sid)
        if cfg.export.subtitle_style == sid:
            config_mod.set_value("export", "subtitle_style", styles.DEFAULT_ID)
            cfg.export.subtitle_style = styles.DEFAULT_ID
        for c in {d.parent.name for d in all_lessons()} | {p.parent.name for p in ws.glob("*/course.json")}:
            if styles.course_style_id(ws, c) == sid:
                styles.set_course_style(ws, c, "")
        return {"ok": True, "lessons": [f"{d.parent.name}/{d.name}" for d in users]}

    @app.post("/api/subtitle-styles/import")
    async def import_style(request: Request, name: str):
        text = (await request.body()).decode("utf-8-sig", errors="replace")
        try:
            s = styles.from_ass(text, name.strip() or "导入的样式")
        except ValueError as e:
            raise HTTPException(400, str(e)) from e
        return style_out(styles.save_style(s))

    @app.put("/api/settings/subtitle-style")
    def set_default_style(body: dict = Body(...)):
        sid = str(body.get("id") or styles.DEFAULT_ID)
        if not styles.get_style(sid):
            raise HTTPException(404, "no such style")
        config_mod.set_value("export", "subtitle_style", sid)
        cfg.export.subtitle_style = sid
        return {"default": sid}

    @app.put("/api/courses/{course}/subtitle-style")
    def set_course_style(course: str, body: dict = Body(...)):
        if not _NAME.match(course) or course in (STANDALONE, UPLOADS, GLOBAL):
            raise HTTPException(400, "bad course")
        sid = str(body.get("id") or "")
        if sid and not styles.get_style(sid):
            raise HTTPException(404, "no such style")
        styles.set_course_style(ws, course, sid)
        return {"course": course, "subtitle_style": sid}

    @app.post("/api/restyle")
    def restyle_lessons(body: dict = Body(...)):
        """Apply the current Styles to a Course (`course`) or to every Lesson using a Style (`style`)."""
        if body.get("course"):
            c = str(body["course"])
            dirs = [d for d in all_lessons() if d.parent.name == c and (d / "exports").is_dir()]
        else:
            dirs = style_users(str(body.get("style") or ""))
        return restyle(dirs, bool(body.get("burn")))

    # ---------- glossaries ----------
    @app.get("/api/glossaries")
    def glossaries():
        out = []
        ids = [GLOBAL] + sorted({p.parent.parent.name for p in ws.glob("*/*/content.json")} - {STANDALONE, UPLOADS}
                                | {p.parent.name for p in ws.glob("*/glossary.yaml")} - {STANDALONE, UPLOADS})
        for gid in ids:
            g = Glossary.load(glossary_path(gid))
            ts = list(g.terms.values())
            out.append({"id": gid, "count": len(ts),
                        "candidates": sum(t.status != CONFIRMED for t in ts),
                        "conflicts": sum(bool(t.conflict) for t in ts)})
        return out

    @app.get("/api/glossary/{gid}")
    def glossary(gid: str):
        g = Glossary.load(glossary_path(gid))
        lessons = [d.name for d in all_lessons() if d.parent.name == (STANDALONE if gid == GLOBAL else gid)]
        return {"id": gid, "path": str(g.path), "lessons": lessons,
                "terms": [t.to_dict() | {"key": t.key} for t in
                          sorted(g.terms.values(), key=lambda t: (t.status == CONFIRMED, t.key))]}

    @app.put("/api/glossary/{gid}")
    def save_glossary(gid: str, body: dict = Body(...)):
        path = glossary_path(gid)
        terms = []
        for d in body.get("terms", []):
            if not str(d.get("source", "")).strip():
                continue
            d = {k: v for k, v in d.items() if k != "key"}
            terms.append(Term.from_dict(d))
        g = Glossary(path, terms)
        g.save()
        return {"ok": True, "count": len(g)}

    @app.post("/api/glossary/{gid}/apply")
    def apply_glossary(gid: str):
        """Re-run correct → export for every finished Lesson that uses this Glossary."""
        course = STANDALONE if gid == GLOBAL else gid
        queued = []
        for d in all_lessons():
            if d.parent.name != course:
                continue
            les = Lesson.open(d, ws)
            if les.stage_done("terms"):
                queued.append(jobs.submit(target=str(d), from_stage="correct").id)
        return {"queued": queued}

    return app


def serve(cfg: Config, host: str = "127.0.0.1", port: int = 8765, open_browser: bool = True) -> None:
    import threading
    import webbrowser

    import socket

    import uvicorn

    for candidate in range(port, port + 20):      # the default port may be taken by something else
        with socket.socket() as sock:
            if sock.connect_ex((host, candidate)) != 0:
                port = candidate
                break
    url = f"http://{host}:{port}/"
    if open_browser:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    print(f"Lectern workbench: {url}  (Ctrl-C to stop)")
    uvicorn.run(create_app(cfg), host=host, port=port, log_level="warning")
