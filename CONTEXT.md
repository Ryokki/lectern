# Lectern

A local-first study workbench that turns foreign-language (currently English) technical course videos into material for deep learning: an accurate, traceable bilingual transcript first, then structure and study aids built on it. Explicitly not a "watch less" summariser: the aim is real understanding and retention, not the feeling of having learned.

## Language

**Course**:
An ordered collection of **Lessons** on one subject (e.g. CSAPP). Owns the **Glossary** shared by its Lessons. Optional: a Lesson may stand alone.
_Avoid_: series, playlist, collection

**Lesson**:
One source video and everything derived from it. The unit of work; all **Stages** read from and write to it.
_Avoid_: project, job, task, video (the video is only the Lesson's media)

**Sentence**:
One complete spoken sentence in a **Lesson**, with its time range, **Source text** and **Translation**. The unit of translation and (later) dubbing.
_Avoid_: utterance, line

**Segment**:
One screenful of bilingual subtitle: a contiguous piece of a **Sentence** with its own time range and the matching parts of Source text and Translation. A Sentence has one or more Segments; Segments never span Sentences.
_Avoid_: line, cue, subtitle, dialogue

**Source text** / **Translation**:
The words as spoken (in the source language) and their rendering in the target language, held together on the same **Sentence** / **Segment**.
_Avoid_: en/zh (languages are properties of the Lesson, not of the terms)

**Chapter**:
A titled, time-ranged section of a **Lesson** with a short summary. The anchor for later study aids (checkpoint questions, **Concepts**).
_Avoid_: section, part

**Slide**:
A text-bearing still from a **Lesson**'s video (a lecture slide, a diagram, a quoted page) with the time range it is on screen and the text on it. **Content**: found by a **Stage**, regenerable. Its text is evidence for how **Terms** are spelled; the still itself is study material.
_Avoid_: keyframe, screenshot, frame (those are how it is found, not what it is)

**Glossary**:
The set of **Terms** for a **Course**, used to keep recognition, correction and translation consistent, and read by the learner as study material.
_Avoid_: dictionary, term list, custom terms

**Term**:
One domain expression in a **Glossary**: source form, preferred translation, explanation, and where it is first taught. A Term is either *candidate* (proposed by a Stage, regenerable **Content**) or *confirmed* (decided by the learner, part of the **Learner record**).
_Avoid_: keyword, entity

**Stage**:
One step of turning a **Lesson** from raw media into finished output (e.g. fetch, transcribe, correct, translate, export). Stages run in order; each records its result on the Lesson so later stages can be re-run without repeating earlier ones.
_Avoid_: step, phase

**Export**:
A file produced from a **Lesson** for consumption: the study page, burned-in video, subtitle files, Markdown notes. Exports are disposable outputs; editing one never changes the Lesson.
_Avoid_: output, artifact

**Subtitle Style** (字幕样式):
A named visual look of the bilingual subtitles (fonts, sizes, colours, outline, which language sits where), used for the burned-in video, the .ass **Export** and the study page. One built-in Style; learners save their own, or import an old .ass template as one. A **Course** may pick its Style; otherwise the default Style applies.
_Avoid_: style preset, template, theme (主题 already means the Lesson's subject and the light/dark look)

**Content**:
Everything the **Stages** derive from the media (transcript, translations, chapters, candidate terms). Regenerable: re-running a Stage may overwrite it.
_Avoid_: data, results

**Learner record**:
What the learner themselves produces or decides (confirmed terms, their own translations of Sentences, Sentences they have checked, **Marks**, answers). A learner's translation replaces the machine Translation everywhere it is shown, and lapses if the Sentence's Source text later changes. Anchored to Content by time or Sentence, and never touched by re-running a Stage.
_Avoid_: user data, progress

**Mark** (标记):
The learner's own mark on one **Sentence** while studying: *没懂* (stuck there; open until they say they understand it) and/or a *note*. A 没懂 Mark keeps the explanations the learner asked for. Anchored by the Sentence's time and Source text as they were when marked: if a Stage re-run changes the transcript, it moves to the Sentence covering the same time and shows the original text.
_Avoid_: bookmark, star, highlight (the page has no "important" mark: a note says why it matters)

**Dub script** (future):
The target-language text to be spoken for a **Sentence** when dubbing. May be shortened or reworded to fit timing; never written back to the **Translation**.
_Avoid_: dubbing subtitle

**Concept** (future):
A unit of knowledge taught in the material (e.g. "LRU-K replacement"). The long-term organising unit: a **Course** ultimately becomes a map of Concepts, each anchored to where it is taught; videos are source material for Concepts.
_Avoid_: topic, knowledge point (in code), keyword

## Relationships

- A **Course** has many **Lessons** and one **Glossary**; a **Lesson** belongs to at most one Course
- A **Lesson** has many **Sentences** (ordered by time), many **Chapters** and many **Slides**; each **Sentence** has one or more **Segments**
- A **Lesson** passes through **Stages** in a fixed order
- An **Export** is derived from a **Lesson** (one-way); subtitle-bearing Exports are rendered with one **Subtitle Style**
- A **Lesson** holds **Content** (regenerable) and a **Learner record** (never regenerated); the Learner record points into the Content, never the reverse

## Flagged ambiguities

- "转录" was used loosely for both the transcription **Stage** and the bilingual transcript shown in the study page **Export** — they are distinct.
- "Project" was the early name for what is now **Lesson**.
- Subtitle text (close to speech, for timing) vs. reading text (cleaned, paragraphed) — v1 uses only the former; a separate reading text may come later.
