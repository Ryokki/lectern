# Lesson files are the source of truth; Content and Learner record are stored apart

Each Lesson keeps its state in its own files (`content.json` for regenerable Content, `learner.json` for the Learner record, Glossaries as YAML), and every subtitle, video, page or note is an Export derived one-way from them. The original scripts chained SRT/ASS files stage to stage, which lost the pairing between source and translation and left nowhere for glossary, review flags, or (later) the web UI and dubbing to live. Content and Learner record are split so re-running any Stage can freely overwrite Content without ever destroying what the learner confirmed or wrote.

## Considered Options

- **SQLite per workspace**: better querying, but not hand-editable during `--review` and not diff-friendly for a learner who wants their notes under git. A SQLite index may be added later as a cache derived from the files, never as the source of truth.
- **Keep SRT as the interchange format**: rejected; cannot carry Sentence/Segment structure, term status, or flags.

## Consequences

- Editing an Export (e.g. fixing a typo in an `.srt`) does not change the Lesson; fixes must go into the Lesson and be re-exported.
- Learner record entries reference Content by time range or Sentence, so Content regeneration must keep those anchors resolvable.
