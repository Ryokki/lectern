# ASR runs locally via mlx-audio; term accuracy is owned by the correct Stage, not the recogniser

Speech recognition runs locally on Apple Silicon through mlx-audio so models can be swapped by configuration; human platform captions are preferred when available. The front-runner (Cohere Transcribe 2.0, best open model on long-form and code-entity English as of 2026-12) accepts no prompt or custom vocabulary, so we deliberately do not depend on recogniser biasing for jargon: the correct Stage, using the Course and global Glossary plus video title/description, fixes mis-heard terms with a recorded before/after. Choosing the most accurate recogniser and repairing terms afterwards beats a weaker recogniser that can be prompted.

## Considered Options

- **Whisper (+ initial_prompt)**: supports prompting, but no longer state of the art and prone to hallucination/repetition on long audio.
- **Qwen3-ASR with Glossary in the prompt**: kept as the alternative default if benchmarking shows biasing matters more than raw accuracy.
- **Cloud API by default (ElevenLabs Scribe)**: best long-form accuracy at ~$0.25/h, but breaks the free/local default; offered as an optional backend.

## Consequences

- The default model is chosen by a quick benchmark on real course videos at implementation time, and may change without revisiting this ADR.
- The correct Stage is mandatory for ASR-sourced transcripts and skipped for human captions.
