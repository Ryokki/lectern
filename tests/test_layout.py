from lectern import layout
from lectern.model import Sentence, Word


def sentence(text, target, start=0.0, step=0.5):
    words = [Word(w, start + i * step, start + i * step + 0.4) for i, w in enumerate(text.split())]
    return Sentence(0, words[0].start, words[-1].end, text, words=words, target=target)


def test_screens_needed():
    assert layout.screens_needed("short one.", "短句") == 1
    assert layout.screens_needed("x" * 10, "中" * 60) == 3


def test_pieces_valid_requires_exact_source():
    s = sentence("the reason is that it flushes pages", "原因是它会刷页")
    assert layout.pieces_valid(s, ["the reason is", "that it flushes pages"], ["原因是", "它会刷页"], 2)
    assert not layout.pieces_valid(s, ["the reason is", "that it flushes page"], ["原因是", "它会刷页"], 2)
    assert not layout.pieces_valid(s, ["the reason is that it flushes pages"], ["原因是它会刷页"], 2)
    assert not layout.pieces_valid(s, ["the reason is", "that it flushes pages"], ["完全", "不同的译文内容"], 2)


def test_segments_timed_from_words():
    s = sentence("a b c d e f", "一二三四五六", start=10.0)
    segs = layout.segments_from_pieces(s, ["a b c", "d e f"], ["一二三", "四五六"])
    assert segs[0].start == 10.0 and segs[-1].end == s.end
    assert segs[1].start == s.words[3].start
    assert segs[0].end == segs[1].start  # small inner gap closed


def test_fallback_split_covers_everything():
    s = sentence("one two three, four five six seven, eight nine ten eleven twelve",
                 "一二三，四五六七，八九十十一十二")
    src, tgt = layout.fallback_split(s, 3)
    assert " ".join(src).split() == s.source.split()
    assert "".join(tgt) == s.target
    assert len(src) == len(tgt) == 3 and all(src) and all(tgt)


def test_display_target():
    assert layout.display_target("我们来看，缓冲池。") == "我们来看  缓冲池"


def test_retime_words_after_correction():
    words = [Word("a", 0, 1), Word("be", 1, 2), Word("tree", 2, 3), Word("index", 3, 4)]
    out = layout.retime_words(words, "a B-tree index")
    assert [w.text for w in out] == ["a", "B-tree", "index"]
    assert out[1].start == 1 and out[1].end == 3
    assert out[2].start == 3


def test_rebalance_moves_cut_to_follow_speech():
    from lectern.model import Segment
    segs = [Segment(0.0, 1.4, "We're going to make two assumptions", "关于我们要为其生成代码的编程语言，"),
            Segment(1.4, 5.0, "about the languages.", "我们做两个假设。")]
    out = layout.rebalance_target(segs)
    assert "".join(g.target for g in out) == "".join(g.target for g in segs)
    assert max(layout.target_cps(g) for g in out) <= max(layout.target_cps(g) for g in segs)


def test_rebalance_leaves_readable_sentence_alone():
    from lectern.model import Segment
    segs = [Segment(0, 3, "a", "你好，"), Segment(3, 6, "b", "世界。")]
    assert layout.rebalance_target(segs) is segs


def test_linger_extends_into_silence_only():
    from lectern.model import Segment
    a = Segment(0.0, 1.0, "x", "那么这些槽里放什么呢那么这些槽里放什么呢")   # 20 chars in 1 s
    b = Segment(1.6, 3.0, "y", "好")
    layout.linger([a, b])
    assert a.end == 1.6        # stopped by the next screen
    c = Segment(10.0, 11.0, "z", "那么这些槽里放什么呢")
    layout.linger([c])
    assert abs(c.end - (10.0 + 10 / layout.MAX_TARGET_CPS)) < 1e-9
