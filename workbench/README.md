# Workbench — QC gates and templates

Dependency-free Python 3 tools that gate every generated story before it enters
inventory. See the [project README](../README.md) for the full pipeline and
[docs/adversarial-review-v4.md](../docs/adversarial-review-v4.md) for how these tools
were reviewed and hardened.

## Tools

```bash
# Banned phrases, Han-character count, numeral extraction, ledger arithmetic
python3 qc_check.py <story.md>

# Length grading, hook check, pronoun direction, ledger anchors, name collisions
python3 qc_gate.py <story.md> --protagonist <name> --anchors "<anchor1,anchor2>"

# Whole-batch collision check
python3 qc_gate.py --batch-dir <dir>

# Style statistics: dialogue ratio, repetition, outline-copying signals
python3 qc_stats.py <story.md>
```

`qc_gate.py` maintains a global character-name registry in `name_registry.json`
(created on first run; see `name_registry.example.json`). Anchors may be written in
Arabic or Chinese numerals — both are normalized before comparison.

## Templates

The `templates/` folder holds the paper trail every story carries (Chinese originals,
used in production):

1. `01-project-init.md` — project file: premise, character cards, reversal chain, paywall point
2. `02-writing-contract.md` — per-chapter contract: required facts, emotion beats, ledger references
3. `03-ledger-and-foreshadowing.md` — the single source of truth for numbers, plus the foreshadowing registry
4. `04-review-checklist.md` — the human review checklist behind the automated gates
5. `05-chapter-commit.md` — commit record: new facts, registry updates, proofreading log
