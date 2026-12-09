# AI Novel Workflow

A structured workflow for producing Chinese web-novel short stories with LLMs, designed so a solo creator can go from a one-line idea to a publishable 9,000-12,000 word story in about a week.

## The 8-step pipeline

1. **Positioning** — one sentence: genre, audience, emotional hook
2. **Hook generation** — score candidate hooks on outrageousness, writability, emotional intensity
3. **Character cards** — each character gets one secret, one bottom line, two signature lines
4. **Story outline** — six beats: hurt -> awaken -> leave -> pursue -> regret -> choose
5. **Chapter outlines** — incident within the first 300 words, ~1,500 words per chapter
6. **Chapter drafting** — generate chapter by chapter, always re-pasting the character card for consistency
7. **De-AI-flavor editing** — remove stock phrases, check continuity of names, timelines, and props
8. **Packaging & review** — title, blurb, and a post-mortem of what worked

## Key formula

`Outrageousness = identity contrast x misunderstanding stacking x evidence reversal`

The target genre (urban romance / "wife-chasing crematorium" stories) rewards bold plots, but only when every reversal is planted early and paid off late — the workflow tracks foreshadowing explicitly.

## What's in this repo

- `hooks-10-scored.md` — 10 candidate hooks scored on outrageousness, writability and emotional intensity
- `character-card-example.md` — worked character cards (secret, bottom line, signature lines per character)
- `outline-example.md` — six-beat story outline plus 7 chapter outlines
- `chapter-prompt-example.md` — a full chapter-drafting prompt with cards and outlines pre-filled
- A worked example: the first story produced with this pipeline ("The Full-Time Wife with Three Property Certificates") is in drafting, chapter 3 underway

## Roadmap

- Automated consistency checks across chapters (names, timelines, objects)
- Parallel drafting of multiple candidate chapters with scoring
- A small workbench UI to manage hooks, cards, and drafts in one place


## Case study

[The Landlady's Ledger](case-study-landladys-ledger.md) — the full 8-step workflow run: 7 chapters / 10,314 hanzi, then a 12,163-hanzi first-person adaptation, with `qc_check.py` verifying banned words and every ledger identity.
