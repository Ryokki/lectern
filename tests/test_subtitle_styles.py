from pathlib import Path

from lectern import subtitle_styles as S
from lectern.config import Config, set_value

CSAPP_TOP_DOWN = """[Script Info]
ScriptType: v4.00+
ScaledBorderAndShadow: yes
PlayResX: 1280
PlayResY: 720

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: English,Noto Sans CJK SC,30,&H00FFFFFF,&H00412A2C,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,1.5,1.2,2,10,10,25,1
Style: Chinese,Noto Sans CJK SC,40,&H00FFFF00,&H00FFFFFF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,1.2,1.2,8,10,10,25,1

[Events]
"""


def test_import_ass_template():
    s = S.from_ass(CSAPP_TOP_DOWN, "csapp")
    assert s.layout == "split"                       # Chinese aligned top, English bottom
    assert s.target.color == "#00FFFF"               # &H00FFFF00 is BGR → cyan
    assert s.target.size == 60 and s.source.size == 45   # 720p sizes scaled to 1080p
    assert s.target.bold and not s.source.bold
    # and back to ASS at 720p: the original numbers return
    zh, en = S.ass_styles(s, 720)
    assert zh.startswith("Style: Target,Noto Sans CJK SC,40,&H00FFFF00,") and ",8,40,40,25,1" in zh
    assert en.startswith("Style: Source,Noto Sans CJK SC,30,&H00FFFFFF,")


def test_import_rejects_template_without_both_lines():
    try:
        S.from_ass(CSAPP_TOP_DOWN.replace("Style: English", "Style: Default"), "x")
    except ValueError:
        return
    raise AssertionError("should reject")


def test_split_layout_writes_two_events():
    s = S.SubtitleStyle(layout="split")
    assert len(S.ass_dialogue(s, "0:00:01.00", "0:00:02.00", "中", "en")) == 2
    s.layout, s.target_first = "stacked", False
    (ev,) = S.ass_dialogue(s, "0:00:01.00", "0:00:02.00", "中", "en")
    assert ev.endswith(",Source,,0,0,0,,en\\N{\\rTarget}中\n")


def test_save_list_and_course_choice(tmp_path: Path):
    root = tmp_path / "styles"
    ws = tmp_path / "ws"
    mine = S.save_style(S.SubtitleStyle(id="", name="我的 黄字"), root)
    assert mine.id and mine.id != S.DEFAULT_ID
    assert [s.id for s in S.list_styles(root) if not s.builtin] == [mine.id]
    cfg = Config(workspace=ws)
    assert S.resolve(cfg, "algo", root=root).id == S.DEFAULT_ID
    cfg.export.subtitle_style = mine.id                      # the configured default
    assert S.resolve(cfg, "algo", root=root).id == mine.id
    other = S.save_style(S.SubtitleStyle(id="", name="other"), root)
    S.set_course_style(ws, "algo", other.id)                 # a Course's own choice wins
    assert S.resolve(cfg, "algo", root=root).id == other.id
    S.delete_style(other.id, root)                           # a deleted Style falls back
    assert S.resolve(cfg, "algo", root=root).id == mine.id


def test_from_dict_clamps_bad_values():
    s = S.SubtitleStyle.from_dict({"name": "x", "layout": "weird", "target": {"color": "red", "size": 9999}})
    assert s.layout == "stacked" and s.target.color == "#FFFFFF" and s.target.size == 200


def test_set_value_in_section(tmp_path: Path):
    p = tmp_path / "c.toml"
    p.write_text('workspace = "~/L"\n\n[export]\nburn = true  # keep me\nstyle = ""\n\n[asr]\nmodel = "m"\n')
    set_value("export", "subtitle_style", "csapp", p)
    set_value("export", "subtitle_style", "bustub", p)
    text = p.read_text()
    assert text.count("subtitle_style") == 1 and 'subtitle_style = "bustub"' in text
    assert "# keep me" in text and text.index("subtitle_style") < text.index("[asr]")


def test_lesson_choice_wins_and_burn_is_tracked(tmp_path: Path):
    root, ws = tmp_path / "styles", tmp_path / "ws"
    lesson = ws / "algo" / "l1"
    lesson.mkdir(parents=True)
    cfg = Config(workspace=ws)
    a = S.save_style(S.SubtitleStyle(id="", name="a"), root)
    b = S.save_style(S.SubtitleStyle(id="", name="b"), root)
    S.set_course_style(ws, "algo", a.id)
    S.set_lesson_style(lesson, b.id)
    assert S.resolve_with_source(cfg, "algo", lesson, root)[0].id == b.id
    assert S.resolve_with_source(cfg, "algo", lesson, root)[1] == "lesson"
    S.set_lesson_style(lesson, "")                       # follow the Course again
    assert S.resolve_with_source(cfg, "algo", lesson, root) == (S.get_style(a.id, root), "course")
    S.record_burn(lesson, a)
    assert S.burned_style(lesson)["fingerprint"] == a.fingerprint()
    a.target.size += 4                                   # editing the Style makes the burned video stale
    assert S.burned_style(lesson)["fingerprint"] != a.fingerprint()


def test_presets_are_listed_read_only_and_never_shadowed(tmp_path):
    from lectern import subtitle_styles as S
    root = tmp_path / "styles"
    ids = [s.id for s in S.list_styles(root)]
    assert ids[0] == "default" and {"classic", "boxed", "listening"} <= set(ids)
    assert all(s.builtin for s in S.list_styles(root))
    # a user style named like a preset gets its own id instead of overwriting the preset
    saved = S.save_style(S.SubtitleStyle.from_dict({"name": "classic"}), root=root)
    assert saved.id == "classic-2"
    assert S.get_style("classic", root).name == "经典白字（推荐）"
    import pytest
    with pytest.raises(ValueError):
        S.delete_style("classic", root)
