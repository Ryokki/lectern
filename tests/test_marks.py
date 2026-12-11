"""Marks (没懂 / 笔记): anchoring across re-runs, learner.json migration, the API and the explanation prompt."""

import json

from fastapi.testclient import TestClient

from lectern import explain
from lectern.config import Config
from lectern.glossary import GlossaryView
from lectern.model import Content, LearnerRecord, Mark, Segment, Sentence
from lectern.server.app import create_app
from lectern.workspace import Lesson


def sent(i, start, end, source, target="中"):
    return Sentence(id=i, start=start, end=end, source=source, target=target, flags=[],
                    segments=[Segment(start, end, source, target)])


def mark_on(s, **kw):
    return Mark(id="m1", sentence=s.id, start=s.start, end=s.end, source=s.source, **kw)


def test_mark_stays_on_its_sentence():
    S = [sent(0, 0, 4, "Hello."), sent(1, 4, 9, "A stack frame.")]
    assert mark_on(S[1]).place(S) == (1, False)


def test_mark_follows_its_text_when_ids_shift():
    old = sent(1, 4, 9, "A stack frame.")
    new = [sent(0, 0, 2, "Hi."), sent(1, 2, 4, "Hello."), sent(2, 4.1, 9, "A stack frame.")]
    assert mark_on(old).place(new) == (2, False)


def test_mark_on_changed_text_goes_to_most_overlap_and_says_so():
    old = sent(1, 4, 9, "A stak frame.")
    new = [sent(0, 0, 5, "Hello there."), sent(1, 5, 9, "A stack frame.")]
    assert mark_on(old).place(new) == (1, True)
    assert mark_on(old).place([sent(0, 20, 30, "Later.")]) == (None, False)


def test_learner_json_migration_and_round_trip():
    old = {"version": 1, "notes": [], "bookmarks": [], "edits": {"1": {"source": "x", "target": "y"}}, "reviewed": {}}
    L = LearnerRecord.from_dict(old)
    assert L.marks == [] and L.edits["1"]["target"] == "y"
    L.marks.append(mark_on(sent(1, 4, 9, "A."), stuck="open", thread=[{"q": "", "a": "x"}]))
    again = LearnerRecord.from_dict(json.loads(json.dumps(L.to_dict())))
    assert again.marks[0].stuck == "open" and again.marks[0].thread[0]["a"] == "x"
    assert "notes" not in L.to_dict()


def test_context_marks_the_recent_sentences_and_window():
    c = Content(sentences=[sent(i, i * 10.0, i * 10.0 + 9, f"line {i}", f"第{i}句") for i in range(100)])
    ctx = explain.context(c, GlossaryView(), 50, "what is X?")
    assert ">>> [08:00] line 48" in ctx and ">>> [08:20] line 50" in ctx and ">>> [07:50]" not in ctx
    assert "[05:00] line 30" in ctx and "[04:50]" not in ctx              # 3 minutes before
    assert "[13:20] line 80" in ctx and "[13:30]" not in ctx              # 5 minutes after
    assert "中文字幕：第50句" in ctx and "学习者的具体疑问：what is X?" in ctx


def test_follow_up_messages_replay_the_thread():
    c = Content(sentences=[sent(0, 0, 4, "Hello.")])
    msgs = explain.messages(c, GlossaryView(), 0, [{"q": "", "a": "A1"}, {"q": "Q2", "a": "A2"}], "Q3")
    assert [m["role"] for m in msgs] == ["system", "user", "assistant", "user", "assistant", "user"]
    assert msgs[3]["content"].startswith("Q2") and msgs[5]["content"].startswith("Q3")
    assert "学习者没有写具体疑问" in msgs[1]["content"]


def test_split_answer_and_stuck_point():
    a = "**卡点：** stability 指什么\n\n正文 [03:24]。\n===追问===\n1. 为什么？\n- 怎么办\n还有呢\n第四个"
    body, qs = explain.split_answer(a)
    assert body.endswith("正文 [03:24]。") and qs == ["为什么？", "怎么办", "还有呢"]
    assert explain.stuck_point(a) == "stability 指什么"


def make_lesson(ws):
    les = Lesson.create(ws, "cs143", "l1")
    les.content.sentences = [sent(0, 0, 4, "Hello there.", "你好。"), sent(1, 4, 9, "This is a stack frame.", "这是栈帧。")]
    for st in ("fetch", "transcribe", "terms", "correct", "translate", "chapters", "export"):
        les.mark_stage(st, True)
    les.save()
    return les


def test_api_marks_flow(tmp_path):
    make_lesson(tmp_path)
    client = TestClient(create_app(Config(workspace=tmp_path)))
    base = "/api/lessons/cs143/l1/marks"

    m = client.post(base, json={"sentence": 1, "stuck": "open"}).json()
    assert m["stuck"] == "open" and m["i"] == 1
    assert client.get("/api/library").json()["courses"][0]["lessons"][0]["open_marks"] == 1
    again = client.post(base, json={"sentence": 1, "note": "栈帧 = 一次调用的现场"}).json()
    assert again["id"] == m["id"] and again["note"] and again["stuck"] == "open"      # same mark

    done = client.put(f"{base}/{m['id']}", json={"stuck": "done"}).json()
    assert done["stuck"] == "done" and done["resolved"]
    assert "栈帧 = 一次调用的现场" in client.get("/lesson/cs143/l1").text

    client.post("/api/lessons/cs143/l1/export")
    notes = (tmp_path / "cs143" / "l1" / "exports" / "notes.md").read_text(encoding="utf-8")
    assert "[!note] ✎ 笔记" in notes and "[!question]- ❓ 没懂" in notes and "已弄懂" in notes

    assert client.put(f"{base}/{m['id']}", json={"stuck": "", "note": ""}).json()["deleted"]
    assert Lesson.open(tmp_path / "cs143" / "l1", tmp_path).learner.marks == []
    assert client.post(base, json={"sentence": 9, "stuck": "open"}).status_code == 404
    assert client.put(f"{base}/{m['id']}", json={"stuck": "x"}).status_code == 404


def test_explain_without_llm_key_says_why(tmp_path, monkeypatch):
    make_lesson(tmp_path)
    cfg = Config(workspace=tmp_path)
    for k in (cfg.llm.api_key_env, "DEEPSEEK_API_KEY", "LECTERN_LLM_API_KEY", "OPENAI_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    client = TestClient(create_app(cfg))
    m = client.post("/api/lessons/cs143/l1/marks", json={"sentence": 1, "stuck": "open"}).json()
    r = client.post(f"/api/lessons/cs143/l1/marks/{m['id']}/explain", json={})
    assert r.status_code == 400 and r.json()["detail"]
