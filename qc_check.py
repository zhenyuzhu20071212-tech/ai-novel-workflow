#!/usr/bin/env python3
"""Chapter QC for AI-generated fiction: banned-word scan + ledger check.

Two failure modes dominate AI-drafted serial fiction:

1. **Formulaic phrasing** — a small set of stock expressions that make
   prose read as machine-written. This script scans a chapter file for
   a banned-word list and reports hit counts per word. The production
   standard is 0 hits.

2. **Ledger drift** — numbers invented in chapter 1 (rents, debts,
   prices) get silently contradicted in chapter 5. The fix used in the
   case study: lock a canonical ledger before generation, then verify
   its arithmetic mechanically after every chapter. The LEDGER below is
   the canonical ledger of "The Landlady's Ledger" （房产证全职太太）;
   each entry is an arithmetic identity that must hold, and the script
   also checks that the key figures actually appear in the text when
   the full book is scanned.

Usage:
    python3 qc_check.py CHAPTER.md [MORE.md ...]
    python3 qc_check.py --ledger-only

Exit code 0 = all checks pass, 1 = any failure.
"""

import re
import sys

# Stock AI-prose phrases banned in this workflow (production standard: 0).
BANNED_WORDS = ["不禁", "仿佛", "嘴角勾起", "心中一紧", "深吸一口气", "空气凝固", "时间静止"]

# Canonical story ledger: (description, lhs, rhs) arithmetic identities.
# All amounts in CNY yuan. Locked before generation; chapters may only
# reference these figures, never invent new ones.
LEDGER = [
    ("Office rent total: 26,000 x 36 months", 26_000 * 36, 936_000),
    ("Apartment rent total: 4,500 x 36 months", 4_500 * 36, 162_000),
    ("Joint-account withdrawals: 6,500x12 + 7,500x12 + 9,500x12",
     6_500 * 12 + 7_500 * 12 + 9_500 * 12, 282_000),
    ("Joint account split: rent 162,000 + allowance 120,000",
     162_000 + 120_000, 282_000),
    ("Allowance total: 2,000x12 + 3,000x12 + 5,000x12",
     2_000 * 12 + 3_000 * 12 + 5_000 * 12, 120_000),
    ("Renewal rent: 26,000 + 30%", 26_000 * 1.3, 33_800),
    ("Renewal due: deposit + 3 months = 4 x 33,800", 33_800 * 4, 135_200),
    ("Second renewal: 33,800 + 30%", 33_800 * 1.3, 43_940),
    ("Ring half-share owed: 62,000 / 2", 62_000 / 2, 31_000),
]

# Figures that must appear somewhere in a full-book scan (digit forms).
KEY_FIGURES = ["26,000", "936,000", "282,000", "162,000", "120,000",
               "33,800", "135,200", "43,940", "62,000", "31,000", "580"]


def scan_banned_words(text: str) -> dict:
    """Return {word: hit_count} for every banned word."""
    return {word: text.count(word) for word in BANNED_WORDS}


def check_ledger() -> bool:
    """Verify every ledger identity. Returns True if all hold."""
    ok = True
    for desc, lhs, rhs in LEDGER:
        holds = abs(lhs - rhs) < 0.01
        ok = ok and holds
        print(f"  [{'OK' if holds else 'FAIL'}] {desc} -> {lhs:g} vs {rhs:g}")
    return ok


def check_key_figures(text: str) -> dict:
    """Return {figure: present} for digit-form key figures."""
    normalized = text.replace("，", ",")
    return {fig: (fig in normalized) for fig in KEY_FIGURES}


def hanzi_count(text: str) -> int:
    """Count CJK characters (the word-count unit for Chinese fiction)."""
    return len(re.findall(r"[一-鿿]", text))


def main(argv) -> int:
    if "--ledger-only" in argv:
        print("Ledger arithmetic:")
        return 0 if check_ledger() else 1

    paths = [a for a in argv[1:] if not a.startswith("-")]
    if not paths:
        print(__doc__)
        return 2

    all_ok = True
    combined = ""
    for path in paths:
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        combined += text
        print(f"== {path} ({hanzi_count(text)} hanzi) ==")
        hits = scan_banned_words(text)
        total = sum(hits.values())
        for word, n in hits.items():
            flag = "OK" if n == 0 else "FAIL"
            if n:
                all_ok = False
            print(f"  [{flag}] banned word {word}: {n} hit(s)")
        print(f"  banned-word total: {total} (standard: 0)")

    print("Ledger arithmetic:")
    if not check_ledger():
        all_ok = False

    print("Key figures present in scanned text:")
    for fig, present in check_key_figures(combined).items():
        print(f"  [{'OK' if present else 'absent'}] {fig}")

    print("QC:", "PASS" if all_ok else "FAIL")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
