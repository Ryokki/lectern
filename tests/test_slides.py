import numpy as np

from lectern.model import Content, Slide
from lectern.slides import SAMPLE_FPS, SAMPLE_H, SAMPLE_W, Still, build_slides, find_stills, slide_block


def _video(seconds, slide_at):
    """Synthetic samples: a speaker moving on the right half, slides on the left that change at given times."""
    rng = np.random.default_rng(0)
    n = seconds * SAMPLE_FPS
    frames = np.zeros((n, SAMPLE_H, SAMPLE_W), np.float32)
    for i in range(n):
        t = i / SAMPLE_FPS
        k = sum(t >= a for a in slide_at)
        frames[i, :, : SAMPLE_W // 2] = 40 + 50 * k          # the slide
        frames[i, :, SAMPLE_W // 2:] = rng.uniform(0, 255, (SAMPLE_H, SAMPLE_W // 2))  # the speaker
    return frames


def test_finds_each_slide_once_despite_a_moving_speaker():
    stills = find_stills(_video(40, [10, 25]))
    assert len(stills) == 3
    starts = [round(s) for s, _ in stills]
    assert starts == [0, 10, 25]
    assert all(at >= start for start, at in stills)


def test_static_video_is_one_still():
    frames = np.full((40, SAMPLE_H, SAMPLE_W), 100, np.float32)
    assert len(find_stills(frames)) == 1


def test_build_slides_drops_logos_and_speaker_shots_and_merges_bullets():
    logo = "MSE"
    stills = [
        Still(0, 1, [logo, "I'M FINE"]),                                   # speaker only
        Still(10, 11, [logo, "Types of Coupling:", "1. Operational Coupling", "I'M FINE"]),
        Still(20, 21, [logo, "Types of Coupling:", "1. Operational Coupling", "2. Developmental Coupling"]),
        Still(30, 31, [logo, "I'M FINE"]),                                 # speaker only again
        Still(40, 41, [logo, "Conway's Law", "Design follows communication"]),
        Still(50, 51, [logo]),
    ]
    slides = build_slides(stills, duration=60)
    assert [(s.start, s.end, s.at) for s in slides] == [(10, 30, 21), (40, 50, 41)]
    assert slides[0].text == ["Types of Coupling:", "1. Operational Coupling", "2. Developmental Coupling"]
    assert all(logo not in s.text for s in slides)


def test_slide_block_only_when_slides_are_shown():
    slides = [Slide(10, 20, 11, "media/slides/000.jpg", ["BusTub", "Buffer Pool"]),
              Slide(20, 30, 21, "media/slides/001.jpg", ["Buffer Pool", "LRU-K"])]
    assert slide_block(slides, 0, 5, "Slides") == ""
    assert slide_block([], 0, 100, "Slides") == ""
    assert slide_block(slides, 15, 25, "Slides") == "\n\nSlides:\nBusTub\nBuffer Pool\nLRU-K"


def test_slides_round_trip_through_content():
    c = Content(slides=[Slide(1.0, 2.0, 1.5, "media/slides/000.jpg", ["a b"])])
    assert Content.from_dict(c.to_dict()).slides == c.slides
    assert Content.from_dict({"sentences": []}).slides == []
