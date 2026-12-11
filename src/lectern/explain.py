"""Explanations for a 没懂 Mark: the AI works out the stuck point from the transcript around it and explains it,
grounded in this Lesson (transcript, slide text, Glossary, chapters), with follow-up questions to offer."""

from __future__ import annotations

import re

from .glossary import GlossaryView
from .model import Content
from .util import fmt_time

BEFORE, AFTER = 180.0, 300.0     # seconds of transcript given around the marked Sentence
RECENT = 3                       # the Sentences up to the mark, one of which is most likely the stuck one
FOLLOWUPS = "===追问==="

SYSTEM = f"""你是一门英文技术课的助教。学习者在看这节课的视频（中英双语字幕），刚刚按下「没懂」，视频已暂停。逐字稿里 >>> 标出的是按键前最近的几句，他多半卡在其中，但卡点也可能来自更早的内容。

回答规则：
1. 用简体中文。技术术语保留英文原词，第一次出现时括号附中文。不要客套，不要用标题。
2. 第一行以「**卡点：**」开头，用一句话说出你判断他卡在哪（具体到概念或说法）。卡点只能来自他已经听到的内容（>>> 最后一句及之前），不能是老师还没讲到的东西。学习者写了具体疑问时，卡点就是那个疑问。
3. 讲解正文不超过 150 字：先给结论，再结合老师在课里的例子或原话解释。引用逐字稿时写时间戳，格式严格为 [mm:ss]。课件文字或术语表能帮上忙时就用上。只有中文字幕错到影响理解时才指出翻译问题。
4. 只依据给出的逐字稿、课件文字和术语表。必须用课外知识时，单独起一段，以「📎 课外补充：」开头。
5. 如果 >>> 之后几分钟内老师会专门展开讲这个卡点，正文最后单独一行写「老师在 [mm:ss] 会展开讲：」加几个字说明讲什么。没有就不写。
6. 最后单独一行写「{FOLLOWUPS}」，下面写 3 个学习者接下来最可能想问的问题，每行一个，每个不超过 25 个字，不要编号。"""

FOLLOW_UP = f"\n（直接回答这个问题，不要再写「卡点」那一行，150 字以内；最后照样写「{FOLLOWUPS}」和 3 个问题。）"


def _ts(t: float) -> str:
    return f"[{fmt_time(t)}]"


def context(content: Content, view: GlossaryView, at: int, question: str = "") -> str:
    """The first user message: what the learner has heard around Sentence index `at`, and what helps explain it."""
    S = content.sentences
    lo = max(0, at - RECENT + 1)
    t0, t1 = S[lo].start - BEFORE, S[at].end + AFTER
    lines = [(">>> " if lo <= i <= at else "") + f"{_ts(s.start)} {s.source}"
             for i, s in enumerate(S) if t0 <= s.start <= t1]
    recent = "\n".join(f"{_ts(S[i].start)} {S[i].source}\n  中文字幕：{S[i].target}" for i in range(lo, at + 1))
    seen, terms = set(), []
    for i in range(max(0, lo - RECENT), at + 1):
        for t in view.find(S[i].source):
            if t.key not in seen:
                seen.add(t.key)
                terms.append(t)
    slides = [x for x in content.slides if x.start <= S[at].end and x.end >= S[lo].start - 30 and x.text]
    parts = [f"课程主题：{content.theme}"] if content.theme else []
    if content.chapters:
        parts.append("章节：\n" + "\n".join(f"{_ts(c.start)} {c.title}（{c.title_source}）：{c.summary}" for c in content.chapters))
    if terms:
        parts.append("术语表（相关部分）：\n" + "\n".join(
            f"- {t.source} → {t.source if t.keep_source else t.target}：{t.explanation}" for t in terms))
    if slides:
        parts.append("当时屏幕上的课件文字：\n" + "\n---\n".join("\n".join(x.text) for x in slides))
    parts.append("逐字稿（按「没懂」前约 3 分钟到之后约 5 分钟；>>> 为按键前最近的几句）：\n" + "\n".join(lines))
    parts.append(f"按「没懂」前最近的几句（附中文字幕）：\n{recent}")
    parts.append(f"学习者的具体疑问：{question}" if question else "学习者没有写具体疑问。")
    return "\n\n".join(parts)


def messages(content: Content, view: GlossaryView, at: int, thread: list[dict], question: str) -> list[dict]:
    """The conversation for the next answer. `thread` holds the earlier rounds ({"q", "a"}), oldest first."""
    if not thread:
        return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": context(content, view, at, question)}]
    msgs = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": context(content, view, at, thread[0]["q"])}]
    for turn, q in zip(thread, [t["q"] for t in thread[1:]] + [question]):
        msgs += [{"role": "assistant", "content": turn["a"]}, {"role": "user", "content": (q or "继续讲") + FOLLOW_UP}]
    return msgs


def split_answer(answer: str) -> tuple[str, list[str]]:
    """The explanation and the suggested follow-up questions."""
    body, _, rest = answer.partition(FOLLOWUPS)
    qs = [re.sub(r"^\s*(?:[-•*]|\d+[.、)])\s*", "", x).strip() for x in rest.splitlines()]
    return body.strip(), [q for q in qs if q][:3]


def stuck_point(answer: str) -> str:
    """The AI's one-line guess at what the learner was stuck on ("" if it did not give one)."""
    m = re.search(r"卡点[:：]\**\s*(.+)", answer)
    return m.group(1).replace("**", "").strip() if m else ""
