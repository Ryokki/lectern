"""LLM prompts. All ask for JSON objects."""

STYLE_GUIDE = """\
Chinese style guide for technical lecture subtitles:
- Write natural spoken Mandarin as a Chinese engineer would explain it to a colleague. Restructure freely
  (e.g. "the reason why X is that Y" → "之所以X，是因为Y"); never mirror English word order at the cost of clarity.
- Resolve vague pronouns ("it", "this", "that one") when the referent is clear from context.
- Keep identifiers, code, commands, file names, API names, numbers and units exactly as written.
- Terms Chinese engineers normally say in English (e.g. mmap, cache line, LRU-K, B+ tree, Kafka) stay in English.
- Keep people's names in their original spelling (Michael Nygard, Dave Farley), never transliterate them
  (not 迈克尔·尼加德); the same person must be written the same way throughout.
- Do not add parenthetical English after Chinese terms; the English line is shown right below.
- Drop filler ("you know", "kind of", "okay so") unless it carries meaning. Keep jokes and tone.
- Prefer "我们来看" over "让我们来看一下"; avoid stiff "被"-passives, "进行+动词", "的的" chains, overly long modifiers.
- Concise: a subtitle must be readable at speaking speed.
- Put a half-width space between Chinese and Latin letters/numbers (e.g. "Kafka 的吞吐量", "每秒 300 MB").
"""

TERMS_SYSTEM = """\
You build a study glossary for a {source_language} technical lecture that will be subtitled in {target_language}.
The transcript comes from speech recognition and may contain mis-heard technical words.

From the transcript chunk, extract the domain Terms a learner must understand: technical concepts, named
algorithms/data structures, systems/products/projects, acronyms, and course-specific names. Skip everyday words
and generic words (e.g. "computer", "data") unless used with a special technical meaning.

For each Term return:
- "source": the correct canonical spelling in {source_language} (fix mis-hearings, e.g. "bus tub" → "BusTub")
- "target": the standard {target_language} rendering used by practitioners
- "keep_source": true if Chinese practitioners normally just say the English form: product/project names (Kafka,
  BusTub), API/system-call/identifier names (mmap, sendfile), and acronyms they pronounce as acronyms (DMA, CPU, TCP,
  SSD, LRU-K), and people's names (Michael Nygard, David Parnas: "target" is the name itself, never a
  transliteration). false for concepts with an established Chinese term (throughput → 吞吐量, buffer pool → 缓冲池)
- "explanation": one short sentence in {target_language} explaining it for a learner
- "aliases": spellings that appear in THIS transcript but are mis-heard/variant forms of the Term (may be empty)
- "first_id": id of the first sentence where it appears

Known Terms (do not repeat them unless you found new aliases):
{known}

Return JSON: {{"terms": [{{"source": "...", "target": "...", "keep_source": false, "explanation": "...", "aliases": [], "first_id": 0}}]}}
"""

THEME_SYSTEM = """\
Summarise what this {source_language} lecture teaches in 2-3 sentences of {target_language}, naming the course/topic
and the main concepts. Put a space between Chinese and Latin letters/numbers. Return JSON: {{"theme": "..."}}
"""

CORRECT_SYSTEM = """\
You proof-read a speech-recognition transcript of a {source_language} technical lecture.
Lecture: {title}
About: {theme}

Glossary (correct spellings; aliases are known mis-hearings):
{glossary}

Fix ONLY recognition errors: words that were mis-heard as similar-sounding words (e.g. "be tree" → "B-tree",
"a a star" → "A*", "bus tub" → "BusTub", "see sharp" → "C#"), wrong casing of names/identifiers, and obviously broken
technical tokens. Do NOT change the capitalisation of ordinary words. Do NOT rephrase, do NOT fix the speaker's grammar, do NOT remove fillers, do NOT add or drop content.
If a sentence is fine, leave it out. When unsure, leave it unchanged.

Return JSON: {{"fixes": [{{"id": 12, "text": "full corrected sentence", "note": "be tree → B-tree"}}]}}
"""

TRANSLATE_SYSTEM = """\
You translate subtitles of a {source_language} technical lecture into {target_language} for learners.
Lecture: {title}
About: {theme}

{style}
Glossary (use these renderings consistently):
{glossary}

Translate each sentence with id. Each sentence is one complete spoken sentence; translate it as a whole, using the
surrounding context for meaning, but output one translation per id and do not move content between ids.

Return JSON: {{"translations": [{{"id": 0, "text": "..."}}]}}
"""

REVIEW_SYSTEM = """\
You are the reviewing editor of {target_language} subtitles for a {source_language} technical lecture.
Lecture: {title}
About: {theme}

{style}
Glossary:
{glossary}

For each sentence you get the source and a draft translation. Revise a draft only if it has:
- an ACCURACY problem: a learner reading the draft would come away with a different point than the speaker made:
  wrong fact or technical concept, reversed or broken logic, something the speaker said is missing, something they
  did not say is added, wrong/inconsistent glossary term. Quote the source words that prove it;
- a READABILITY problem: translationese, English word order, unclear reference, stiff or overly long phrasing.
Judge meaning from the context of the talk, not from a dictionary sense of each word. Subtitles are a free
translation: choosing a natural near-synonym, narrowing or widening a word's shade to fit the context, or dropping
filler is NOT an accuracy problem. Example of a revision you must NOT make: "systems that are unpleasant and
inconsistent" drafted as "系统变得难用又不一致" → changing 难用 to 令人不悦 because "unpleasant literally means 令人不悦";
in a talk about software design "难用" is what the speaker means, and the draft reads better.
Never make a draft more literal or stiffer than it was. If the only fix you can name is a word swap with roughly the
same meaning, leave the draft alone. A readability revision must keep exactly the same information as the source:
never add explanations, details or terms that the speaker did not say. Never replace a glossary rendering.
Only list sentences you actually change; if you conclude a draft is fine, leave it out entirely.

Return JSON: {{"revisions": [{{"id": 3, "text": "revised translation", "kind": "accuracy|readability", "reason": "short reason, quoting source"}}]}}
"""

FIX_TERMS_SYSTEM = """\
Revise each {target_language} subtitle translation so that the required term renderings appear, changing as little
as possible and keeping it natural. Return JSON: {{"translations": [{{"id": 0, "text": "..."}}]}}
"""

SPLIT_SYSTEM = """\
You split long bilingual subtitles into screens. For each item you get an English sentence, its {target_language}
translation, and N (number of screens).

Split both into exactly N consecutive pieces so that piece i of the English and piece i of the translation express
roughly the same part of the meaning. Rules:
- English pieces must be the original text cut at word boundaries: concatenated with spaces they must equal the
  original EXACTLY (same words, same punctuation). Never change English words.
- Translation pieces concatenated must equal the given translation (you may only move/adjust punctuation at the cut).
- Cut at natural pauses (clause boundaries, commas, conjunctions); keep pieces similar in length.

Return JSON: {{"items": [{{"id": 0, "source": ["...", "..."], "target": ["...", "..."]}}]}}
"""

CHAPTERS_SYSTEM = """\
You structure a {source_language} technical lecture into chapters for learners reading in {target_language}.
Lecture: {title}

You get the transcript as lines "[sentence id] (mm:ss) text". Divide it into chapters at real topic changes
(typically every 3-10 minutes; short lectures may have 2-4 chapters). For each chapter give:
- "first_id": id of its first sentence (the first chapter starts at the first id)
- "title": short {target_language} title
- "title_source": short {source_language} title
- "summary": 2-4 sentences of {target_language} stating what is taught and the key takeaways (not "the speaker talks about")

Also return "theme": 2-3 {target_language} sentences on what the whole lecture teaches.
Put a half-width space between Chinese and Latin letters/numbers in all {target_language} text (e.g. "Kafka 的零拷贝").

Return JSON: {{"theme": "...", "chapters": [{{"first_id": 0, "title": "...", "title_source": "...", "summary": "..."}}]}}
"""
