# Lectern v1 implementation plan

Vocabulary: see `CONTEXT.md`. Decisions: see `docs/adr/`.

## Shape

- Python ≥3.11 package `lectern-cli`, command `lectern`, installed with `uv tool install` / `pipx`. macOS (Apple Silicon) only.
- External tool via brew: `ffmpeg` (with libass). yt-dlp is a Python dependency. `lectern doctor` checks everything.
- Config: `~/.config/lectern/config.toml`, overridable by env (`DEEPSEEK_API_KEY`, `LECTERN_*`).
- Workspace (default `~/Lectern/`):
  ```
  ~/Lectern/
    glossary.yaml                 # global Glossary
    <course>/glossary.yaml        # Course Glossary
    <course>/<lesson>/            # or _standalone/<lesson>/
      media/                      # video.mp4, audio.wav, captions
      content.json                # Content (regenerable)
      learner.json                # Learner record (never regenerated)
      state.json                  # Stage completion
      cache/                      # LLM / ASR caches
      exports/                    # lesson.html, video.subtitled.mp4, *.ass, *.srt, notes.md
  ```

## CLI

```
lectern run <url|file> [--course csapp] [--name l03] [--from STAGE] [--review] [--no-burn] [--speed 1.0]
lectern run <lesson-dir> --from translate     # re-run on an existing Lesson
lectern export <lesson-dir> [--only html,srt,ass,md,video]
lectern terms <course>                        # print / open the Glossary for editing
lectern doctor                                # check ffmpeg, yt-dlp, models, API key
```

## Stages

| # | Stage | Writes |
|---|---|---|
| 1 | fetch | media, title/description/source url, human captions if any |
| 2 | transcribe | words with timestamps → Sentences (human captions preferred; else ASR via mlx-audio) |
| 3 | terms | candidate Terms into the Course (or global) Glossary; `--review` pauses here |
| 4 | correct | Source text fixes with before/after, using the Glossary (skipped for human captions) |
| 5 | translate | ① draft → ② review/rewrite (+ confirmed-Term fix) → ③ split into Segments → ④ re-balance, linger, flag |
| 6 | chapters | Chapters with title + summary |
| 7 | export | lesson.html, video.subtitled.mp4 (default on), .ass/.srt, notes.md |

Terms runs before correct because correction needs the Glossary. A Stage is skipped once done (no input fingerprinting); `--from` forces a re-run from a Stage onward and `--until` stops after one. Failures stop the run and keep progress; the on-disk LLM cache makes a re-run cheap.

## Work order

1. **Repo & package skeleton**: pyproject, `src/lectern/`, move old scripts to `legacy/`, `.gitignore`, config, workspace, `doctor`.
2. **Model & store**: dataclasses for Lesson Content / Learner record / Glossary; JSON + YAML IO; Stage runner with state + `--from`.
3. **fetch + transcribe**: yt-dlp wrapper (human captions only, never auto-captions); ASR backend interface on mlx-audio; word → Sentence segmentation. **Quick ASR comparison** (Cohere 2.0 vs Qwen3-ASR vs Whisper turbo) on 1–2 real lectures; pick default. Result: Cohere 2.0 (Qwen3-ASR agrees on 98–99.7% of words but gives no word timestamps via mlx-audio and is ~1.5× slower; Whisper turbo failed to load in mlx-audio).
4. **LLM client**: OpenAI-compatible, JSON output, retry, on-disk cache.
5. **correct + terms**: prompts, Glossary merge (global < course; confirmed > candidate), `--review` pause.
6. **translate**: draft / review / split / checks; style guide; Term rendering rules.
7. **chapters**.
8. **exports**: subtitle ASS (one built-in Style preset scaled to resolution) + SRT, burn with ffmpeg (VideoToolbox), `lesson.html` (single file, player + clickable bilingual transcript + chapters + glossary), `notes.md`.
9. **Quality pass**: run end-to-end on real lectures (15-445, CSAPP, ByteByteGo), read output, tune prompts until good.
10. **README** (positioning vs "feel-like-learning" tools, install, usage), unit tests for pure logic (segmentation, splitting/alignment, glossary merge, exporters).

## Out of scope for v1

Web UI, checkpoint questions, Concept map, slide keyframes, dubbing, playlists, writing into an Obsidian vault, migrating old `output/`, formal evaluation framework.
