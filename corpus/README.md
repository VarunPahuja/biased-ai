# Corpus

This folder holds the raw source material — unmodified essays, blog posts, and interview
transcripts — that the extraction pipeline (Stage 2) will read to produce decision tuples and
personality profiles. Quality matters enormously here because nothing downstream corrects for a
bad input: extraction, retrieval, transferability scoring, and every generated perspective all
trace back to what is stored in this folder, so a mangled, truncated, or off-topic source file
silently degrades every stage built on top of it.

## People

| person_id | name | files | source_type | stance | status |
|---|---|---|---|---|---|
| graham | Paul Graham | 0 | Essays — paulgraham.com | Pro-VC, pro-ambition, move fast | empty |
| levels | Pieter Levels | 0 | Blog — levels.io | Anti-VC, bootstrap, solo founder | empty |
| lu | Yiren Lu | 0 | Essay — yirenlu.com | Cofounder breakup, vision misalignment | empty |
| gascoigne | Joel Gascoigne | 0 | Fast Company interview + blog | Burnout, cofounder departure, layoffs | empty |
| hashmi | Saud Hashmi | 0 | Blog post | College startup failure, non-US perspective | verified — single source (only one post with decision-narrative density on his Medium profile; all others are lifestyle/advice content) |
| zavadskiy | Maxim Zavadskiy | 0 | Blog post | Pivot paralysis, indie founder | empty |
| fishkin | Rand Fishkin | 0 | Blog — sparktoro.com | VC regret, strategy flip consequences | empty |
| kahl | Arvid Kahl | 0 | Blog + book — thebootstrappedfounder.com | Bootstrap exit, nuts-and-bolts founder | empty |

Status values: `empty` (no files yet) | `collected` (files added, not yet spot-checked) |
`verified` (spot-checked against source and passing eval/test_stage_1.py)

## File naming convention

Files must be named: `{person_id}_{short_description}.txt`

Example: `graham_do_things_that_dont_scale.txt`

Meta files must match the same base name with a `.meta.json` extension:
`graham_do_things_that_dont_scale.meta.json`

`short_description` should be a short snake_case slug describing the piece (e.g. the essay
title or the topic of the post) so files are identifiable at a glance without opening them.

## Quality bar

A source file is acceptable only if it meets all of the following:

- Plain text only — no HTML, no markdown, no JSON
- Minimum 500 words
- A single coherent piece — one essay, one post, one interview transcript (not a mash-up of
  multiple pieces, not a partial excerpt of a longer work)
- Contains at least one clear decision narrative: a situation, a choice that was made, and an
  outcome or consequence that followed
- No AI-generated or AI-summarised content — this must be the person's own original writing or
  a direct transcript of their own words

## Meta file format

Every `.txt` file must have a matching `.meta.json` file with exactly this schema:

```json
{
  "person_id": "string",
  "name": "string",
  "source_url": "string",
  "date_published": "string (YYYY-MM-DD or year only if exact date unknown)",
  "content_type": "essay | blog_post | interview | book_excerpt",
  "word_count": number,
  "decision_types_present": ["funding", "cofounder", "pivot", "quit", "hiring"],
  "notes": "string — why this piece was chosen, what decisions it contains"
}
```

See `corpus/meta_template.json` for a copy-paste starting point.
