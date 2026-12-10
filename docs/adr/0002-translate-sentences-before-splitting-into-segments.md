# Translate whole Sentences, then split into Segments

Translation works on complete Sentences (with neighbouring context, prior translations and the Glossary), is reviewed and rewritten at Sentence level for both accuracy and readability, and only then is split into on-screen Segments: an LLM splits Source text and Translation in parallel, under the hard constraint that the Source pieces concatenate exactly to the original Sentence, so each Segment's timing comes straight from word timestamps by character position. Translating fragment-by-fragment forces the Chinese to follow English word order (the root of "translationese": no room for 之所以…是因为…, dangling pronouns), and rewriting after splitting breaks subtitle/timing alignment. Language quality and screen layout are separate problems, solved in that order.

## Considered Options

- **Split first, translate fragments, align afterwards** (VideoLingo): neighbouring fragments are given as context, but each ≤20-word fragment must get its own matching translation, which locks the Chinese into English order; aligning by exact string matching is also its most common crash source.

## Consequences

- Within one Segment, Source text and Translation correspond only approximately, not word-for-word, because Chinese reorders clauses. Accepted: natural, understandable Chinese matters more for learning than strict per-screen correspondence.
- **Translate and split in one LLM call, no rewrite pass** (OpenCreator "paired translation"): good alignment, but leaves no room for a readability rewrite without re-splitting. We keep its exact-coverage alignment idea but move it after the rewrite.
- **Direct + free translation for every line**: doubles cost and rewrites lines that were already fine; we only rewrite Sentences the review flags.
