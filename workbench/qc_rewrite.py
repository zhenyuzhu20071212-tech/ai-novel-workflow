# qc_rewrite.py — 改稿原地换词检测（迭代第1轮·抖音猎取卡2，来源：阿序AI《AI写小说工作流的3个坑》）
# 用途：AI 改稿回稿后，检测是不是「原地换词」（换了几个词、句式骨架没动）。连续两轮原地换词 = 熔断，整段重生成。
# -*- coding: utf-8 -*-
"""改稿有效性检测：比较改前/改后文本的相似度与句式结构变化。

用法：python3 qc_rewrite.py 改前.md 改后.md
判定：
  相似度 ≥0.92 且句长序列相关性高 → 原地换词（BLOCK：这一轮改稿无效）
  相似度 0.80–0.92 → 改动偏浅（WARN：检查是否只换了词没动结构）
  相似度 <0.80 → 实质改动（PASS）
退出码：BLOCK 为 1，其余 0。阈值可用已知换词稿样本校准后调整本文件常量。
"""
from __future__ import annotations

import difflib
import re
import sys
from pathlib import Path

汉字 = re.compile(r"[一-鿿]")
句切 = re.compile(r"[。！？…]+")

BLOCK线 = 0.92
WARN线 = 0.80


def 读文本(路径: str) -> str:
    try:
        数据 = Path(路径).read_bytes()
    except OSError as e:
        sys.exit(f"读不了文件：{路径}（{e.strerror}）。看看路径对不对。")
    for 编码 in ("utf-8-sig", "gb18030"):
        try:
            return 数据.decode(编码)
        except UnicodeDecodeError:
            continue
    sys.exit(f"认不出这个文件的文字编码：{路径}。另存为 UTF-8 再试。")


def 汉字串(s: str) -> str:
    return "".join(汉字.findall(s))


def ngram集(s: str, n: int = 4) -> set:
    return {s[i:i + n] for i in range(len(s) - n + 1)} if len(s) >= n else set()


def 句长序列(s: str) -> list[int]:
    return [len(汉字.findall(x)) for x in 句切.split(s) if 汉字.search(x)]


def 序列相关(a: list[int], b: list[int]) -> float:
    """句长序列的相似度：逐句对齐比较（取较短长度），1.0=句式骨架完全没动。"""
    n = min(len(a), len(b))
    if n == 0:
        return 0.0
    差 = sum(abs(a[i] - b[i]) for i in range(n))
    均 = (sum(a[:n]) + sum(b[:n])) / (2 * n) or 1
    return max(0.0, 1.0 - (差 / n) / (均 * 2))


def main(前路径: str, 后路径: str, 润色模式: bool = False) -> int:
    前 = 汉字串(读文本(前路径))
    后 = 汉字串(读文本(后路径))
    if not 前 or not 后:
        sys.exit("改前或改后文本没有汉字，无法比较。")

    序列比 = difflib.SequenceMatcher(None, 前, 后).ratio()
    ga, gb = ngram集(前), ngram集(后)
    jaccard = len(ga & gb) / max(len(ga | gb), 1)
    相似度 = (序列比 + jaccard) / 2
    句相关 = 序列相关(句长序列(读文本(前路径)), 句长序列(读文本(后路径)))
    字数变化 = (len(后) - len(前)) / len(前)
    # 实词替换率：2-gram 集合的非重合比例，近似「内容词换了多少」（千问审查 2026-12-11 采纳）
    g2a, g2b = ngram集(前, 2), ngram集(后, 2)
    实词替换率 = 1 - len(g2a & g2b) / max(len(g2a | g2b), 1)

    print(f"改前汉字：{len(前)}；改后汉字：{len(后)}（变化 {字数变化:+.1%}）")
    print(f"文本相似度：{相似度:.3f}（序列比 {序列比:.3f}，4-gram Jaccard {jaccard:.3f}）")
    print(f"句长骨架相关性：{句相关:.3f}（越接近 1 句式越没动）；实词替换率：{实词替换率:.1%}")

    # 原地换词签名：序列比高 + 骨架相关高 + 实词没怎么换。短文本（<500 汉字）与润色模式只 WARN 不 BLOCK，
    # 防误杀正常校订润色（保留好句子只改连接词/禁词是合法润色）。
    换词签名 = 序列比 >= 0.90 and 句相关 >= 0.95 and 实词替换率 < 0.25
    if 换词签名 and not 润色模式 and len(前) >= 500:
        print("\n结论：BLOCK —— 原地换词：词换了、骨架没动，这一轮改稿无效。")
        print("处置：指出具体位置、一次只改一个问题、前后对照验收；连续两轮仍如此则熔断——保留约束清单，整段重新生成。")
        return 1
    if 换词签名 or 相似度 >= WARN线 or (序列比 >= 0.85 and 句相关 >= 0.90):
        原因 = "润色模式" if 润色模式 else ("短文本" if len(前) < 500 else "改动偏浅")
        print(f"\n结论：WARN（{原因}）—— 疑似原地换词或改动偏浅。实质改稿轮须注明本轮解决了哪个具体问题；连续两轮 WARN 按熔断处理。")
        return 0
    print("\n结论：PASS —— 实质改动（结构或信息层面有变化）。")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    参数 = [a for a in sys.argv[1:] if a != "--polish"]
    if len(参数) != 2:
        sys.exit("用法：python3 qc_rewrite.py 改前.md 改后.md [--polish 润色模式只WARN]")
    sys.exit(main(参数[0], 参数[1], 润色模式="--polish" in sys.argv))
