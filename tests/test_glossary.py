from lectern.glossary import Glossary, GlossaryView
from lectern.model import CONFIRMED, Term


def test_confirmed_never_overwritten(tmp_path):
    g = Glossary(tmp_path / "g.yaml", [Term("buffer pool", "缓冲池", status=CONFIRMED)])
    assert g.add_candidate(Term("buffer pool", "缓存池")) == "conflict"
    assert g.terms["buffer pool"].target == "缓冲池"
    assert "缓存池" in g.terms["buffer pool"].conflict


def test_candidate_conflict_recorded_not_dropped(tmp_path):
    g = Glossary(tmp_path / "g.yaml")
    g.add_candidate(Term("page", "页"))
    assert g.add_candidate(Term("page", "页面")) == "conflict"
    assert g.terms["page"].target == "页" and "页面" in g.terms["page"].conflict


def test_roundtrip(tmp_path):
    p = tmp_path / "g.yaml"
    g = Glossary(p, [Term("mmap", "内存映射", keep_source=True, status=CONFIRMED, aliases=["m map"])])
    g.save()
    g2 = Glossary.load(p)
    t = g2.terms["mmap"]
    assert t.keep_source and t.status == CONFIRMED and t.aliases == ["m map"]


def test_course_overrides_global():
    glob = Glossary(None, [Term("page", "页面", status=CONFIRMED)])
    course = Glossary(None, [Term("page", "页", status=CONFIRMED)])
    assert GlossaryView(glob, course).terms["page"].target == "页"


def test_confirmed_global_beats_candidate_course():
    glob = Glossary(None, [Term("cache", "缓存", status=CONFIRMED)])
    course = Glossary(None, [Term("cache", "高速缓存")])
    assert GlossaryView(glob, course).terms["cache"].target == "缓存"


def test_word_boundary_matching():
    v = GlossaryView(Glossary(None, [Term("IO", "I/O"), Term("B+ tree", "B+树", aliases=["b plus tree"])]))
    assert v.find("the ratio is high") == []
    assert [t.source for t in v.find("disk IO is slow")] == ["IO"]
    assert [t.source for t in v.find("we build a b plus tree")] == ["B+ tree"]


def test_mismatches_only_for_confirmed():
    v = GlossaryView(Glossary(None, [Term("buffer pool", "缓冲池", status=CONFIRMED), Term("latch", "闩锁")]))
    assert [t.source for t in v.mismatches("the buffer pool and a latch", "缓存池和锁")] == ["buffer pool"]
    assert v.mismatches("the buffer pool", "缓冲池") == []
