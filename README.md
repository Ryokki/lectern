# Lectern

**Turn a foreign-language technical lecture into a study project.**

Lectern takes an English lecture video (CMU 15-445, CSAPP, Stanford CS143, ByteByteGo, …) and produces an accurate,
traceable bilingual (English ⇄ Simplified Chinese) transcript that you study with, not just a video with subtitles
burned in. It runs locally on your Mac; only translation calls an LLM API (DeepSeek by default; about ¥1–2 for a
30-minute lecture).

## Why another tool?

Plenty of tools will summarise a video, extract "key points" or generate a mind map in seconds. They make you *feel*
like you learned something. The learning-science evidence says otherwise: in Dunlosky et al.'s review of study
techniques (2013), **summarisation, highlighting and re-reading are rated low utility**, while **practice testing and
distributed practice are rated high utility**. Interpolated questions inside a video lecture reduce mind-wandering and
improve retention (Szpunar et al., 2013).

Lectern is built for the second kind of learning. The goal is:

1. **A foundation you can trust (v1, this release).** Every sentence accurate in English *and* Chinese, timed to the
   video, with technical terms handled consistently across a whole course, and every machine change visible and
   traceable, so you never study a mistranslation without knowing it.
2. **Active study on top of it (next).** Checkpoint questions at points in the video, spaced repetition of the
   concepts you got wrong, your own notes attached to sentences.
3. **A course becomes a concept map.** Videos are source material; what you keep is the map of concepts you have
   actually learned, each linked back to the moments that teach it.

Summaries are deliberately not the product. A good transcript plus questions beats a good summary.

## What you get

For each lecture (a *Lesson*), in `~/Lectern/<course>/<lesson>/exports/`:

| File | What it is |
|---|---|
| `lesson.html` | The study page. A single file with video player, bilingual subtitles overlay, a clickable bilingual transcript (click a sentence to jump; replay or loop a sentence), chapters with summaries, the lecture's slides (inline in the transcript, as a grid, and full-size), the lesson's glossary, search, keyboard shortcuts, light and dark themes. Your notes and 没懂 marks are shown, read-only. |
| `video.subtitled.mp4` | The video with bilingual subtitles burned in (Chinese above, English below), for watching anywhere. |
| `notes.md` | Obsidian-friendly notes: chapters with timestamp links, a term table, the bilingual transcript in paragraphs with the slides in place and your notes and 没懂 explanations as callouts, and a list of sentences worth a second look. |
| `subtitles.ass`, `subtitles.{bilingual,zh,en}.srt` | Subtitle files for your own player or editor. |

Anything the machine was unsure about is **flagged, not hidden**: recognition fixes (with the original text), review
rewrites (with the reason), subtitles that are too fast to read. They are highlighted in `lesson.html` and listed in
`notes.md`.

## How it works

```
fetch → slides → transcribe → terms → correct → translate → chapters → export
```

- **fetch**: downloads with yt-dlp (YouTube, Bilibili and most other sites) or takes a local file. Human-made captions
  are used when the platform has them; auto-generated captions never are.
- **slides**: finds the moments the slides change (ignoring the speaker's movement and waiting for build animations
  to finish), keeps one still per slide, and reads its text on-device with Apple Vision. Logos and watermarks are
  dropped; a slide whose bullets appear one by one is kept once, complete. The slide text tells the next stages how
  terms are really spelled.
- **transcribe**: speech recognition runs locally on Apple Silicon through
  [mlx-audio](https://github.com/Blaizzy/mlx-audio) with
  [Cohere Transcribe 2.0](https://huggingface.co/mlx-community/cohere-transcribe-2.0-8bit), the most accurate open
  English ASR model at the time of writing. It gives word-level timestamps; words are grouped into whole sentences.
- **terms**: an LLM reads the whole transcript (and the slide text) and proposes a glossary (`buffer pool` → 缓冲池, `mmap` kept as-is).
  Glossaries live at course level and globally, so a term is translated the same way across every lecture of a course.
  Terms you confirm are never overwritten.
- **correct**: fixes only recognition errors (`be tree` → `B-tree`, `send file` → `sendfile`), guided by the glossary and by the text on the slides shown at that moment.
  The original text is kept next to every fix.
- **translate**: translates **whole sentences** with surrounding context, has a second pass review the drafts for
  accuracy and for translationese, and only then splits each sentence into subtitle screens timed to the speech (see
  [ADR 0002](docs/adr/0002-translate-sentences-before-splitting-into-segments.md)). Chinese reads as natural spoken
  Chinese, not English word order.
- **chapters**: splits the lecture into chapters with titles and summaries.
- **export**: writes the files above.

Stages are resumable: if a run fails (network, API balance), fix the problem and run the same command again. Finished
stages are skipped, and LLM responses are cached on disk.

## Install

Requirements: a Mac with Apple Silicon, [Homebrew](https://brew.sh), [uv](https://docs.astral.sh/uv/), and an API key
for an OpenAI-compatible LLM ([DeepSeek](https://platform.deepseek.com) by default).

```bash
brew install ffmpeg deno             # deno: yt-dlp needs a JavaScript runtime for YouTube
uv tool install lectern-cli          # or: pipx install lectern-cli
export DEEPSEEK_API_KEY=sk-...       # add to your shell profile
lectern doctor                       # checks everything and creates ~/.config/lectern/config.toml
lectern                              # opens the workbench
```

The first run downloads the speech model (a few GB, cached by Hugging Face). To update later:
`uv tool upgrade lectern-cli`.

## Usage

### Workbench

```bash
lectern            # or: lectern serve --port 8765 --no-browser
```

Opens a local web app (localhost only) with:

- **Library**: courses and lessons, their processing state, and how many sentences still need a look.
- **Add video**: paste a link or drop a file. Lessons are processed one at a time in the background, with live
  stage progress and a log. A failed or stopped lesson resumes from where it left off.
- **Study page**: the lesson page described above, served with the original video. While watching:
  - **❓ 没懂** (`Q`, or the button on a transcript row): the video pauses and a card over it explains where you are
    most likely stuck, working it out from the few minutes around that moment. The explanation quotes the lecture
    with clickable timestamps, uses the slides and glossary, says when the lecturer is about to cover it anyway, and
    suggests follow-up questions; ask your own too. Press 懂了 (optionally say it back in one line, kept as a note),
    or skip it for later: the **标记** tab lists what is still unresolved, and the end of the video reminds you.
    Needs an LLM key; one explanation costs about ¥0.01–0.02 with DeepSeek.
  - **✎ 笔记** (`N`): a note on the current sentence, shown under it in the transcript.
- **Review**: the sentences the pipeline flagged (corrected recognition, rewritten translation, term mismatch,
  subtitles too fast). Play each one, mark it fine, or write your own translation. Your translations are kept in
  the Learner record, so re-running a lesson never overwrites them, and exports use them.
- **Glossary**: edit translations, confirm terms, keep a term in English, then re-run the course's lessons from
  the correct stage in one click.
- **Subtitle Styles**: font, size, colour, outline and position of the bilingual subtitles, with a live preview on
  a frame of your own lecture. Save several, import an existing Aegisub `.ass` template as a style, and pick one
  per course. The burned-in video, the `.ass` file and the study page all use it.

### Command line

```bash
# A YouTube lecture, as part of a course (lessons in a course share a glossary)
lectern run "https://www.youtube.com/watch?v=..." --course cs143 --name l11-runtime

# A local file, without the burned-in video
lectern run ~/Movies/lecture.mp4 --course csapp --no-burn

# Review the proposed terms before translating: pauses after the terms stage
lectern run "https://..." --course 15-445 --review
lectern terms 15-445 --edit          # edit the course glossary, set `status: confirmed`
lectern run ~/Lectern/15-445/<lesson>   # continue

# Re-run part of an existing Lesson, e.g. after editing the glossary
lectern run ~/Lectern/cs143/l11-runtime --from correct

# Re-export only some files, or a 0.85x-speed burned video
lectern export ~/Lectern/cs143/l11-runtime --only html,md
lectern export ~/Lectern/cs143/l11-runtime --only video --speed 0.85
```

Then open `exports/lesson.html` in a browser. Keyboard: space play/pause, ←/→ previous/next sentence, R replay
sentence, L loop sentence.

## Configuration

`~/.config/lectern/config.toml` (created by `lectern doctor`):

```toml
workspace = "~/Lectern"
source_language = "English"
target_language = "Simplified Chinese"
cookies_from_browser = ""                  # e.g. "chrome", for sites that need login

[llm]
base_url = "https://api.deepseek.com"      # any OpenAI-compatible endpoint
api_key_env = "DEEPSEEK_API_KEY"
model = "deepseek-flash"                  # draft translation, terms, correction, chapters
review_model = "deepseek-v4-pro"           # review pass; "" to review with `model`
thinking = "off"                           # off | low | high | max; "" for non-DeepSeek APIs
review_thinking = "low"                    # for `review_model`
concurrency = 4

[asr]
model = "mlx-community/cohere-transcribe-2.0-8bit"
prefer_human_captions = true

[export]
burn = true
speed = 1.0
video_bitrate = "auto"
subtitle_style = "default"                 # Subtitle Style id; create/import styles in the workbench (字幕样式)
style = ""                                 # advanced: raw .ass style file (must define Target and Source), overrides subtitle_style
```

Environment overrides: `LECTERN_WORKSPACE`, `LECTERN_LLM_BASE_URL`, `LECTERN_LLM_MODEL`, `LECTERN_LLM_API_KEY`,
`LECTERN_ASR_MODEL`.

## Workspace

```
~/Lectern/
  glossary.yaml                 # global glossary
  <course>/glossary.yaml        # course glossary (overrides global)
  <course>/<lesson>/            # standalone lessons go under _standalone/
    media/                      # video, audio, captions
    content.json                # transcript, translation, chapters (regenerable)
    learner.json                # your own data: notes and 没懂 marks, translations you edited, sentences you checked (never regenerated)
    state.json, cache/          # stage progress, LLM cache
    exports/
```

Lesson files are the source of truth ([ADR 0001](docs/adr/0001-lesson-files-are-source-of-truth.md)); exports are
regenerated from them.

## Docs

- [`CONTEXT.md`](CONTEXT.md): the domain vocabulary (Course, Lesson, Sentence, Segment, Glossary, Term, …)
- [`docs/adr/`](docs/adr/): design decisions and the alternatives considered
- [`docs/plan-v1.md`](docs/plan-v1.md): the v1 plan
- [`docs/plan-marks.md`](docs/plan-marks.md): 没懂 / 笔记 while watching

## Development

```bash
uv sync
uv run pytest
uv run lectern --help
```

The scripts this project grew out of are in [`legacy/`](legacy/).

## Acknowledgements

Ideas and lessons from [VideoLingo](https://github.com/Huanshere/VideoLingo),
[OpenCreator (KrillinAI)](https://github.com/krillinai/OpenCreator), and
[baoyu.io's subtitle notes](https://baoyu.io/blog/translation/subtitle-and-ffmpeg).
