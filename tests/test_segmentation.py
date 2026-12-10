from lectern.model import Word
from lectern.segmentation import cues_to_words, words_to_sentences


def W(text, t, d=0.3):
    return Word(text, t, t + d)


def words_from(text, start=0.0, step=0.35):
    return [W(w, start + i * step) for i, w in enumerate(text.split())]


def test_splits_on_sentence_end():
    ss = words_to_sentences(words_from("This is the first sentence. And here is the second one."))
    assert [s.source for s in ss] == ["This is the first sentence.", "And here is the second one."]
    assert ss[1].start == ss[1].words[0].start


def test_abbreviations_do_not_end_sentence():
    ss = words_to_sentences(words_from("We use e.g. a B+ tree for the index here. Then we scan it."))
    assert ss[0].source.startswith("We use e.g. a B+ tree")
    assert len(ss) == 2


def test_long_pause_ends_sentence():
    ws = words_from("so this is how the buffer pool works") + words_from("next we look at eviction", start=10)
    ss = words_to_sentences(ws)
    assert len(ss) == 2


def test_overlong_sentence_is_capped_at_soft_break():
    text = " ".join(["word"] * 30) + ", " + " ".join(["more"] * 30) + "."
    ss = words_to_sentences(words_from(text), max_words=45)
    assert len(ss) == 2
    assert ss[0].source.endswith(",")
    assert all(len(s.words) <= 45 for s in ss)


def test_tiny_fragment_glued_to_next():
    ss = words_to_sentences(words_from("Okay. So today we talk about joins."))
    assert len(ss) == 1


def test_ids_are_sequential():
    ss = words_to_sentences(words_from("One two three. Four five six. Seven eight nine."))
    assert [s.id for s in ss] == list(range(len(ss)))


def test_cues_to_words_spreads_time():
    ws = cues_to_words([(0.0, 2.0, "hello world"), (2.0, 3.0, "again")])
    assert [w.text for w in ws] == ["hello", "world", "again"]
    assert ws[0].start == 0.0 and abs(ws[1].end - 2.0) < 1e-9 and ws[2].start == 2.0
