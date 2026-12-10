from lectern.exports.subtitles import ass_time, srt_time
from lectern.media import parse_vtt


def test_parse_vtt(tmp_path):
    p = tmp_path / "a.vtt"
    p.write_text("WEBVTT\n\n00:00:01.000 --> 00:00:02.500\nHello <c>world</c>\n\n"
                 "00:00:02.500 --> 00:00:03.000\n[Music]\n\n1:00:03.000 --> 1:00:04.000 align:start\nlate\n")
    cues = parse_vtt(p)
    assert cues == [(1.0, 2.5, "Hello world"), (3603.0, 3604.0, "late")]


def test_time_formats():
    assert ass_time(3723.456) == "1:02:03.46"
    assert srt_time(3723.456) == "01:02:03,456"


def test_auto_caption_detected(tmp_path):
    from lectern.media import is_auto_caption
    auto = tmp_path / "auto.vtt"
    auto.write_text("WEBVTT\n\n00:00:03.760 --> 00:00:05.349\nin<00:00:03.919><c> this</c>\n")
    human = tmp_path / "human.vtt"
    human.write_text("WEBVTT\n\n00:00:01.000 --> 00:00:02.000\nHello world\n")
    assert is_auto_caption(auto) and not is_auto_caption(human)
