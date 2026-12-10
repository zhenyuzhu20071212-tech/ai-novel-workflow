# Adversarial review: how the QC gates reached v4

The gate tools in [`workbench/`](../workbench/) were not trusted on first write. Two
external models were asked to break them, and both converged on the same four defects:

1. **Over-length pieces had no closure loop** — a 5,000-character opening could be
   "fixed" by trimming, destroying its card point.
2. **No cross-story name-collision check** — the generator defaults to a small pool of
   names; two stories in one batch could share a protagonist name.
3. **Ledger checks verified arithmetic, not reference consistency** — `15×120=1800`
   could pass while the text elsewhere said the monthly amount was 20.
4. **No unified publish gate** — checks existed, but nothing said BLOCK.

## What the review found in the checker itself

`qc_check.py` v1 failed its own adversarial run with 23 bugs, including:

- an `eval`-based expression evaluator (replaced with a `Decimal` parser),
- float comparison producing false passes on money arithmetic,
- front-matter stripping that could eat body text,
- zero-equation inputs passing silently,
- Chinese-numeral amounts （八千万， 两百六十万） never extracted.

Regression after the v2 rewrite caught real defects v1 had missed — e.g., two banned
phrases in an already-published answer, which were then fixed in the live post.
**Lesson: the checker needs checking, and gate reports must carry line/column evidence,
not just verdicts.**

## v4 gate rules (current)

- **Length:** ≤ 3,500 Han characters PASS; 3,501–3,800 WARN (compress/rewrite);
  > 3,800 BLOCK (regenerate or compress, then re-run all gates and re-verify the
  ending card point); < 2,000 WARN (expand with targeted scenes, not regeneration).
- **Opening hook:** first paragraph ≤ 100 Han characters and ≤ 5 sentences;
  > 130 BLOCK.
- **Ledger anchors:** L1 — every contract anchor must appear in the text;
  L2 — every total-context value must equal its anchor. Chinese numerals supported
  (Arabic-numeral anchors against Chinese-numeral text false-BLOCK; the gate now
  normalizes both).
- **Self-report cross-check:** the generator emits a `[QC]{han=}{ledger=}{name=}` block;
  the gate compares claimed vs. measured values. Models routinely over-report their
  own length by 20–30%.
- **Name collisions:** same-batch name frequency ≥ 3 BLOCKs; hits against the global
  registry WARN. Renames must re-run the gate.
- **Pronoun direction:** actor/recipient pronoun swaps (who owes whom, who feeds whom)
  are checked per paragraph — a defect class caught in production, now gated.

## Generation contract v4

Every generation prompt carries four sentences the review proved necessary:

1. a **word-budget sentence** (hook ≤ 100, body 2,600–3,200, card point ≤ 150, total ≤ 3,500),
2. a **single-value ledger table** (internal only — anchor numbers must enter the prose
   through narration, never as printed equations),
3. a **no-derivation sentence** (the model must not re-derive numbers mid-text),
4. the **`[QC]` self-report block** requirement.

Defect statistics from each batch's proofreading record feed back into the next batch's
contract — the gates learn from what they catch.
