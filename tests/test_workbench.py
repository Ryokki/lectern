"""Learner edits and the workbench API, on a small hand-built Lesson (no ASR / LLM)."""

from fastapi.testclient import TestClient

from lectern.config import Config
from lectern.model import FLAG_EDITED, Segment, Sentence
from lectern.server.app import create_app
from lectern.workspace import Lesson


def make_lesson(ws):
    les = Lesson.create(ws, "cs143", "l1")
    les.content.media.title = "video"           # generic: the library should show the folder name
    les.content.sentences = [
        Sentence(id=0, start=0.0, end=4.0, source="Hello there.", target="你好。", flags=[],
                 segments=[Segment(0.0, 4.0, "Hello there.", "你好。")]),
        Sentence(id=1, start=4.0, end=9.0, source="This is a stack frame.", target="这是一个栈。",
                 flags=["term_mismatch"], segments=[Segment(4.0, 9.0, "This is a stack frame.", "这是一个栈。")]),
    ]
    for st in ("fetch", "transcribe", "terms", "correct", "translate", "chapters", "export"):
        les.mark_stage(st, True)
    les.save()
    return les


def test_edit_applies_to_export_and_never_touches_content(tmp_path):
    les = make_lesson(tmp_path)
    s = les.content.sentences[1]
    les.learner.edits["1"] = {"source": s.source, "target": "这是一个栈帧。"}
    out = les.content_for_export()
    assert out.sentences[1].target == "这是一个栈帧。"
    assert FLAG_EDITED in out.sentences[1].flags
    assert "".join(g.target for g in out.sentences[1].segments) == "这是一个栈帧。"
    assert les.content.sentences[1].target == "这是一个栈。"   # Content untouched


def test_edit_goes_stale_when_source_changes(tmp_path):
    les = make_lesson(tmp_path)
    les.learner.edits["1"] = {"source": "an older transcript", "target": "旧的人工译文"}
    assert les.learner.edit_for(les.content.sentences[1]) is None
    assert les.content_for_export().sentences[1].target == "这是一个栈。"


def test_api_review_flow(tmp_path):
    make_lesson(tmp_path)
    client = TestClient(create_app(Config(workspace=tmp_path)))

    lib = client.get("/api/library").json()
    [course] = lib["courses"]
    [lesson] = course["lessons"]
    assert (course["id"], lesson["title"], lesson["open_flags"]) == ("cs143", "l1", 1)

    r = client.put("/api/lessons/cs143/l1/sentences/1", json={"target": "这是一个栈帧。"})
    assert r.json()["edit"] == "这是一个栈帧。"
    assert client.get("/api/library").json()["courses"][0]["lessons"][0]["open_flags"] == 0
    assert "这是一个栈帧。" in client.get("/lesson/cs143/l1").text

    client.put("/api/lessons/cs143/l1/sentences/1", json={"target": None})      # revert
    assert client.get("/api/lessons/cs143/l1").json()["sentences"][1]["edit"] is None


def test_api_rejects_path_tricks(tmp_path):
    make_lesson(tmp_path)
    client = TestClient(create_app(Config(workspace=tmp_path)))
    assert client.get("/api/lessons/cs143/..").status_code in (400, 404)
    assert client.get("/api/lessons/../cs143").status_code in (400, 404)
    assert client.get("/files/cs143/l1/..%2Fcontent.json").status_code in (400, 404)
    assert client.get("/api/glossary/..").status_code in (400, 404)


def test_bot_check_becomes_needs_login(tmp_path, monkeypatch):
    import pytest
    import yt_dlp

    from lectern import media

    class Boom:
        def __init__(self, opts): pass
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def extract_info(self, *a, **k):
            raise yt_dlp.utils.DownloadError("ERROR: [youtube] x: Sign in to confirm you're not a bot.")

    monkeypatch.setattr(yt_dlp, "YoutubeDL", Boom)
    with pytest.raises(media.NeedsLogin):
        media.download("https://www.youtube.com/watch?v=x", tmp_path)


def test_set_top_level_keeps_sections(tmp_path):
    import tomllib

    from lectern.config import set_top_level

    p = tmp_path / "config.toml"
    p.write_text('workspace = "~/L"\n# note\ncookies_from_browser = ""\n\n[llm]\nmodel = "m"\n', encoding="utf-8")
    set_top_level("cookies_from_browser", "chrome", p)
    d = tomllib.loads(p.read_text(encoding="utf-8"))
    assert d["cookies_from_browser"] == "chrome" and d["llm"]["model"] == "m" and "# note" in p.read_text()
