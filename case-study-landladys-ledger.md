# Case Study: "The Landlady's Ledger" （房产证全职太太）

How the 8-step workflow in this repo produced a finished romance short
story — and then a second, platform-specific rewrite of it — with every
number in the story mechanically verified.

## Outputs

| Deliverable | Spec | Result |
|---|---|---|
| Original short story | 9,000–12,000 hanzi, 6–8 chapters | 7 chapters, **10,314 hanzi** |
| Zhihu Yanxuan （盐选） submission version | First-person, paywall-tuned | **12,163 hanzi** body + synopsis |
| AI micro-drama adaptation | 3 episodes, 9:16 | Submitted to Chroma Awards S2 — see `ai-microdrama-pipeline` |

## The hook

From 10 scored hooks (see `hooks-10-scored.md`), #1 was selected:
**"The Landlady Housewife."** Lin Zhi, dismissed as a dependent
full-time wife, secretly owns three properties bought outright before
marriage. Her husband's company rents her office building; his first
love lives in her apartment; the "Landlady Lin" he has paid rent to for
three years is his wife. Outrageousness formula from the workflow:
*identity contrast × stacked misunderstandings × evidence reversal* —
all three maxed by a single prop: three property deeds.

## The 8 steps, as executed

1. **One-line positioning** — "A full-time wife audits her marriage like
   a ledger, and the books balance in her favour."
2. **Hook generation** — 10 hooks scored on contrast/misunderstanding/
   reversal; #1 won on all three.
3. **Character cards** — Lin Zhi (29, ex-product-manager), Gu Yanzhou
   (31, startup founder), Xu Man (28, first love), mother-in-law (the
   86-yuan grocery auditor). Cards fixed each character's knowledge
   state per chapter — who knows the landlord's surname, and when.
4. **Master outline** — emotion curve 虐-醒-走-追-悔-选 (hurt → wake →
   leave → chase → regret → choose), six beats.
5. **Chapter outlines** — 7 chapters, each ending on a hook; the deed
   reversal lands in chapter 3, the ledger settlement in chapter 5.
6. **Chapter generation** — one chapter at a time with an LLM, each
   prompt carrying the previous chapter's actual ending plus the locked
   ledger. Model routing: a flagship model for chapters needing dense
   accounting dialogue, a faster model as fallback under rate limits.
7. **De-AI-fication proofread** — every chapter passed through the QC
   below before the next chapter's prompt was written.
8. **Packaging** — full-book compilation, platform comparison, and a
   first-person rewrite for Zhihu Yanxuan (explosion point inside the
   first 300 words, deed reversal at hanzi 3,989 — inside the paywall
   zone, one line of dialogue per paragraph, 6 added scenes).

## The canonical ledger

Numbers are the plot of this story, so they were locked *before*
generation and treated as immutable. Every chapter prompt carried this
table; every proofread checked against it.

| Item | Figure | Derivation |
|---|---|---|
| Office rent | 26,000 / month | 36 months → **936,000** |
| Apartment rent | 4,500 / month | 36 months → **162,000** |
| Joint-account withdrawals | 6,500 / 7,500 / 9,500 by year | 36 payments → **282,000** |
| — of which allowance to Xu Man | 2,000 / 3,000 / 5,000 by year | → **120,000** |
| — identity check | 162,000 + 120,000 | = **282,000** ✓ |
| Renewal rent (+30%) | 33,800 / month | deposit + 3 months = **135,200** |
| Second renewal (+30%) | 43,940 / month | 33,800 × 1.3 |
| Ring on joint account | 62,000 | half owed back → **31,000** |
| Homestay first booking | 580 / night | closing beat |

## QC method (what actually caught errors)

- **Banned-word scan** — seven stock AI-prose phrases
  （不禁 / 仿佛 / 嘴角勾起 / 心中一紧 / 深吸一口气 / 空气凝固 / 时间静止）;
  production standard is 0 hits per chapter. Final book: 0 hits in all
  7 chapters. Automated in `qc_check.py`.
- **Ledger arithmetic** — every identity in the table above is verified
  mechanically (`qc_check.py --ledger-only`). This caught real drift:
  one raw draft priced the office at 28,000/month with a wrong total,
  and another moved a repossession deadline from "next Wednesday" to
  "end of next month," contradicting the previous chapter — five
  places corrected in proofread.
- **Per-chapter proofread before continuing** — the next chapter's
  prompt is built from the *proofread* ending, never the raw draft, so
  errors cannot compound downstream.
- **Knowledge-state check** — the first love secretly learned the
  landlord's surname three years earlier; a screenshot "saved as
  evidence" in chapter 2 pays off in chapter 5. Tracking who-knows-what
  on the character cards kept the reveal honest.

## Platform decision

Fanqie's October 2026 rules require 150k–300k completed words before
signing — a 10k short story cannot use that route. Zhihu Yanxuan
accepts 10k–100k submissions with synopsis + full text, hence the
first-person rewrite. Lesson recorded in the workflow: verify platform
rules *before* production, not after — the rewrite cost a full extra
pass that an earlier check would have folded into the first draft.

## Reproduce the QC

```bash
python3 qc_check.py sample_input.md     # banned words + ledger + figures
python3 qc_check.py --ledger-only       # arithmetic identities only
```
