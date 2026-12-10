# AI Novel Workflow — a contract-first production line for AI-written short fiction

Most AI fiction demos stop at "the model wrote a story." This project treats AI-written
short fiction as a **production system**: every story is generated against a written
contract, checked by automated quality gates, and committed to a fact ledger before it
counts as inventory. The result is a pipeline that has produced **100 gate-passed story
openings with covers, 4 published Zhihu answers, one complete 15,593-character novella,
one manuscript under editorial review at Zhihu Yanxuan, and one AI micro-drama submitted
to the Chroma Awards** — all since December 2026.

## Why this exists

A single LLM generation forgets its own facts: amounts drift, names collide, a "three-day
deadline" becomes five days two chapters later. For commercial short fiction (Zhihu
Yanxuan-style paid short stories, where the paywall sits at 40–50% of the text), those
errors are fatal. This workflow borrows the discipline of software engineering —
contracts, gates, commits — and applies it to fiction.

## The pipeline

```mermaid
flowchart LR
    A[Trend study<br/>Douyin / Zhihu signals] --> B[Topic batch<br/>12 candidates]
    B --> C[Cross-model scoring<br/>3 independent scorers]
    C --> D[Writing contract<br/>facts + ledger + beats]
    D --> E[Generation<br/>Gemini, task mode]
    E --> F{QC gates<br/>qc_check + qc_gate + qc_stats}
    F -->|BLOCK| G[Targeted rewrite<br/>compress / expand / fix]
    G --> F
    F -->|PASS| H[Fact commit<br/>ledger + foreshadowing registry]
    H --> I[Cover generation<br/>+ title verification]
    I --> J[Inventory<br/>publish queue by external score]
    J --> K[Heat monitoring<br/>publish / sign decision]
```

1. **Trend study before topics.** Every topic batch starts with a structured study of
   what is currently working (hooks, engines, seasonal windows). Formulaic engines that
   repeat across batches are down-weighted — creativity is treated as a renewable input,
   not a prompt trick.
2. **Cross-model scoring.** Topics are scored independently by three models
   (mechanism / immersion / hook / differentiation / sustainability, 0–10 each). The
   orchestrator's self-score runs ~5 points hot, so headline decisions use the external
   mean. Calibration findings are documented in
   [docs/scoring-calibration.md](docs/scoring-calibration.md).
3. **Contract-first generation.** No prose is generated without a writing contract:
   the facts that must happen, a single-source ledger of every number (with derivations),
   an emotion beat sheet, a word budget, and a self-report block the model must emit so
   its claims can be machine-checked against the text.
4. **Automated QC gates** (see below). A blocking failure sends the piece back for
   targeted revision — never a silent trim.
5. **Fact commit.** Passing pieces update the story ledger, foreshadowing registry, and
   a global character-name registry, so later chapters and later stories cannot
   contradict what is already established.

## The QC gates

Three dependency-free Python tools in [`workbench/`](workbench/):

| Tool | What it checks |
|---|---|
| `qc_check.py` | Banned-phrase scan (12 stock "AI-flavor" phrases, with line/column evidence), Han-character counting, Chinese/Arabic numeral extraction, ledger arithmetic verified with `Decimal` |
| `qc_gate.py` | Length grading (≤3,500 pass / 3,501–3,800 warn / >3,800 block), opening-hook length, pronoun-direction checks, ledger-anchor consistency (L1 presence, L2 value equality), model self-report vs. measured values, cross-story character-name collisions |
| `qc_stats.py` | Dialogue ratio, punctuation density, repeated-phrase detection, outline-copying signals, scene rhythm |

The gates themselves were adversarially reviewed by two external models; v1 shipped with
23 bugs (including an `eval`-based checker and float-comparison false passes). The review
and regression results are in [docs/adversarial-review-v4.md](docs/adversarial-review-v4.md).
A real gate report on the sample input is in
[examples/qc-report-sample.txt](examples/qc-report-sample.txt).

```bash
python3 workbench/qc_check.py examples/sample_input.md
python3 workbench/qc_gate.py examples/sample_input.md --protagonist <name> --anchors "<ledger anchors>"
```

## Repository map

- [`skill/SKILL.md`](skill/SKILL.md) — the full operating skill: pipeline stages,
  scoring calibration, generation contracts, review gates, and the measured data behind
  each rule (including AI-detection experiments and why they were retired as a gate).
- [`workbench/`](workbench/) — the three QC tools plus
  [templates](workbench/templates/) for project init, writing contracts, ledgers,
  review checklists, and chapter commits.
- [`docs/`](docs/) — scoring calibration and the v4 adversarial-review record.
- [`examples/`](examples/) — scored hooks, character cards, an outline, a prompt
  example, a full case study (*The Landlady's Ledger*), and a sample QC report.

## Production record (as of 2026-12-10)

- 100 story openings passed all gates and are filed with generated covers
- 4 openings published as Zhihu answers, under daily heat monitoring
  (≥1,000 likes or ≥100 comments triggers full-text completion + signing application)
- 1 complete novella (15,593 Han characters), paywall point pre-decided at 47.4%
- 1 manuscript submitted to Zhihu Yanxuan, under producer review
- 1 AI micro-drama (3 episodes, 247.6s) submitted to Chroma Awards Season 2 —
  see [ai-microdrama-pipeline](https://github.com/zhenyuzhu20071212-tech/ai-microdrama-pipeline)

## Design principles

- **Facts are committed, prose is free.** Style can improvise; numbers, names, and
  timelines cannot.
- **The checker needs checking.** Every gate tool goes through adversarial review by a
  model that did not write it.
- **External scores decide.** Self-assessment is biased; independent scorers set the
  publish order.
- **Blocking means blocking.** Over-length or inconsistent pieces are rewritten and
  re-gated in full — never trimmed into compliance.

## License

MIT. The QC tools and templates are free to reuse; the example stories are included for
reference.
