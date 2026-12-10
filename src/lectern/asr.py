"""Speech recognition through mlx-audio (Apple Silicon). Returns timed words."""

from __future__ import annotations

from pathlib import Path

from .model import Word


class ASRError(RuntimeError):
    pass


def _family(model_id: str) -> str:
    m = model_id.lower()
    if "cohere" in m:
        return "cohere"
    if "whisper" in m:
        return "whisper"
    if "parakeet" in m:
        return "parakeet"
    raise ASRError(
        f"Unsupported ASR model {model_id!r}. Supported families: Cohere Transcribe, Whisper, Parakeet "
        "(they provide word timestamps)."
    )


def transcribe(audio: Path, model_id: str, language: str = "en", hint: str = "") -> list[Word]:
    """Transcribe audio to words with timestamps. `hint` (domain terms) is used where the model supports it."""
    try:
        from mlx_audio.stt import load
    except ImportError as e:  # pragma: no cover
        raise ASRError("mlx-audio is not installed (Apple Silicon required)") from e

    family = _family(model_id)
    model = load(model_id)
    if family == "cohere":
        result = model.generate(str(audio), language=language, transcript_mode="clean", word_timestamps=True)
    elif family == "whisper":
        result = model.generate(str(audio), language=language, word_timestamps=True,
                                initial_prompt=hint or None, condition_on_previous_text=False)
    else:
        result = model.generate(str(audio))

    words: list[Word] = []
    for seg in result.segments or []:
        for w in seg.get("words") or []:
            text = (w.get("word") or w.get("text") or "").strip()
            if not text:
                continue
            words.append(Word(text, float(w["start"]), float(w["end"]),
                              w.get("probability") if w.get("probability") is not None else w.get("confidence")))
        if not seg.get("words") and seg.get("text"):
            # no word timings for this segment: spread evenly
            toks = seg["text"].split()
            start, end = float(seg.get("start", 0)), float(seg.get("end", 0))
            step = (end - start) / max(1, len(toks))
            words += [Word(t, start + i * step, start + (i + 1) * step) for i, t in enumerate(toks)]
    if not words:
        raise ASRError("Recogniser returned no words")
    words.sort(key=lambda w: w.start)
    return words
