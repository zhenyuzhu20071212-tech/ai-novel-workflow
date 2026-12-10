# qc_fingerprint.py — 自有文风指纹与漂移监测（迭代第1轮·抖音猎取卡5，来源：InkOS 风格指纹）
# 红线：指纹基线只许来自自有定稿语料（文风蒸馏红线：不模仿在世作者文风）；本脚本只测「与自家基线的距离」，不生成模仿指令。
# -*- coding: utf-8 -*-
"""文风指纹：从自有定稿语料建基线，检测新稿与基线的漂移。

用法：
  建基线：python3 qc_fingerprint.py baseline 语料目录 基线.json
  测漂移：python3 qc_fingerprint.py check 新稿.md 基线.json
指标：平均句长/句长标准差/对话占比/比喻密度/破折号密度/感叹号密度/段长中位数/短段比例。
判定：单项偏离基线中位数 >40% 记 WARN；≥3 项 WARN 记 BLOCK（文风漂移，须人工复核是题材差异还是模型跑偏）。
"""
from __future__ import annotations

import json
import math
import re
import statistics
import sys
from pathlib import Path

汉字 = re.compile(r"[一-鿿]")
句切 = re.compile(r"[。！？…]+")
引号台词 = re.compile(r"“[^”\n]*”|「[^」\n]*」|『[^』\n]*』")
比喻词 = ["仿佛", "如同", "宛如", "犹如", "好似", "宛若", "像是", "就像"]

指标名 = ["平均句长", "句长标准差", "对话占比", "比喻密度", "破折号密度", "感叹号密度", "段长中位数", "短段比例"]


def 读文本(路径: Path) -> str:
    数据 = 路径.read_bytes()
    for 编码 in ("utf-8-sig", "gb18030"):
        try:
            return 数据.decode(编码)
        except UnicodeDecodeError:
            continue
    return ""


def 指纹(文本: str) -> dict:
    总字 = max(len(汉字.findall(文本)), 1)
    千 = 总字 / 1000
    句长 = [len(汉字.findall(s)) for s in 句切.split(文本) if 汉字.search(s)]
    段落 = [l.strip() for l in 文本.splitlines() if l.strip() and not l.strip().startswith("#")]
    段长 = [len(汉字.findall(p)) for p in 段落 if 汉字.search(p)]
    对话字 = sum(len(汉字.findall(q)) for q in 引号台词.findall(文本))
    return {
        "平均句长": round(statistics.mean(句长), 2) if 句长 else 0,
        "句长标准差": round(statistics.pstdev(句长), 2) if len(句长) > 1 else 0,
        "对话占比": round(对话字 / 总字, 3),
        "比喻密度": round(sum(文本.count(w) for w in 比喻词) / 千, 2),
        "破折号密度": round(文本.count("——") / 千, 2),
        "感叹号密度": round((文本.count("！") + 文本.count("!")) / 千, 2),
        "段长中位数": statistics.median(段长) if 段长 else 0,
        "短段比例": round(sum(1 for x in 段长 if x <= 10) / max(len(段长), 1), 3),
    }


def 建基线(语料目录: str, 输出: str) -> int:
    # 基线语料只收正文文件（合集/开头/正文），合同与校订记录会污染文风基线。
    文件 = sorted(p for p in Path(语料目录).rglob("*.md") if any(k in p.name for k in ("合集", "开头", "正文")))
    指纹集 = []
    for f in 文件:
        t = 读文本(f)
        if len(汉字.findall(t)) >= 1000:
            指纹集.append((f.name, 指纹(t)))
    if not 指纹集:
        sys.exit(f"语料目录 {语料目录} 里没有 ≥1000 汉字的 .md 文件，建不了基线。")
    基线 = {k: round(statistics.median([fp[k] for _, fp in 指纹集]), 3) for k in 指标名}
    Path(输出).write_text(json.dumps({"基线": 基线, "样本": [n for n, _ in 指纹集]}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"基线已建：{len(指纹集)} 篇样本 → {输出}")
    for k in 指标名:
        print(f"  {k}：{基线[k]}")
    return 0


def 测漂移(新稿: str, 基线文件: str) -> int:
    基线 = json.loads(Path(基线文件).read_text(encoding="utf-8"))["基线"]
    fp = 指纹(读文本(Path(新稿)))
    警告 = 0
    print(f"新稿指纹 vs 基线（{基线文件}）：")
    for k in 指标名:
        b, v = 基线[k], fp[k]
        偏离 = abs(v - b) / b if b else (0 if v == 0 else 1)
        标记 = ""
        if 偏离 > 0.4:
            警告 += 1
            标记 = "  ← WARN 偏离>40%"
        print(f"  {k}：新稿 {v} / 基线 {b}（偏离 {偏离:.0%}）{标记}")
    if 警告 >= 3:
        print(f"\n结论：BLOCK —— {警告} 项指标漂移，文风明显偏离自家基线。人工复核：题材差异可豁免，模型跑偏须重生成或定向改写。")
        return 1
    if 警告:
        print(f"\n结论：WARN —— {警告} 项指标偏离，复核后记录豁免理由或局部修正。")
        return 0
    print("\n结论：PASS —— 文风在自家基线内。")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) == 4 and sys.argv[1] == "baseline":
        sys.exit(建基线(sys.argv[2], sys.argv[3]))
    if len(sys.argv) == 4 and sys.argv[1] == "check":
        sys.exit(测漂移(sys.argv[2], sys.argv[3]))
    sys.exit("用法：qc_fingerprint.py baseline 语料目录 基线.json | check 新稿.md 基线.json")
