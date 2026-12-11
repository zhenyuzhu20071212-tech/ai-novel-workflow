# qc_loss.py — 改稿信息流失审计（迭代第2轮·抖音卡3，借鉴「AI 防御性写作越改越怂」自写）
# 查 AI 改稿把具体信息改没：数字丢失、限定词（可能/似乎/大概…）密度上升、篇幅无故缩水。
# 与 qc_rewrite 分工：qc_rewrite 查「换词没换骨架」，本脚本查「改完信息量净流失」。
# 用法：python3 qc_loss.py 改前.md 改后.md
# 退出码：0=PASS/WARN，1=BLOCK（账本级金额数字丢失或多处数字丢失）。限定词只 WARN 人工判定，防误杀悬疑叙述的合理不确定。
# -*- coding: utf-8 -*-
from __future__ import annotations

import re
import sys
from collections import Counter
from pathlib import Path

汉字 = re.compile(r"[一-鿿]")
阿拉伯数 = re.compile(r"\d+(?:\.\d+)?")
中文数 = re.compile(r"[一二三四五六七八九十百千万亿两]+(?=[元块两斤年月日天次个万亿])")
限定词 = ["可能", "也许", "似乎", "大概", "某种程度上", "某种", "差不多", "好像", "或许", "应该算是", "说不定", "多少有点", "隐隐", "隐约"]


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


def 数汉字(s: str) -> int:
    return len(汉字.findall(s))


def 数字清单(s: str) -> Counter:
    # 裸「一/两」多为量词习惯（一块一块），信息量低，不计入丢失判定防误杀
    c = Counter(阿拉伯数.findall(s)) + Counter(中文数.findall(s))
    c.pop("一", None)
    c.pop("两", None)
    return c


def 限定密度(s: str) -> float:
    n = 数汉字(s)
    if n == 0:
        return 0.0
    return sum(s.count(w) for w in 限定词) * 1000 / n


def main() -> int:
    if len(sys.argv) < 3:
        print("用法：python3 qc_loss.py 改前.md 改后.md")
        return 2
    前, 后 = 读文本(sys.argv[1]), 读文本(sys.argv[2])
    前字, 后字 = 数汉字(前), 数汉字(后)
    前数, 后数 = 数字清单(前), 数字清单(后)
    丢失 = 前数 - 后数
    新增 = 后数 - 前数
    前限, 后限 = 限定密度(前), 限定密度(后)
    print(f"汉字数：{前字} → {后字}（{后字 - 前字:+d}）")
    print(f"数字条目：改前 {sum(前数.values())} 个 → 改后 {sum(后数.values())} 个")
    print(f"限定词密度（/千汉字）：{前限:.2f} → {后限:.2f}")

    问题 = []
    if 丢失:
        明细 = "、".join(f"「{k}」×{v}" for k, v in sorted(丢失.items()))
        金额级 = [k for k in 丢失 if re.fullmatch(r"\d{3,}(?:\.\d+)?", k) or "万" in k or "千" in k]
        if 金额级 or len(丢失) >= 3:
            问题.append(("BLOCK", f"数字丢失：改前有、改后无的数字 {明细}——含账本级金额或多处丢失，逐个核是改稿删掉还是换了写法，账本数字须恢复"))
        else:
            问题.append(("WARN", f"数字丢失（小额）：改前有、改后无的数字 {明细}——概括润色可接受，人工确认非账本数字"))
    if 新增:
        明细 = "、".join(f"「{k}」×{v}" for k, v in sorted(新增.items()))
        问题.append(("WARN", f"数字新增：改后多出 {明细}——核是否改稿编造新数字，未登记先入账本"))
    if (前限 > 0 and 后限 >= 前限 * 2 and 后限 - 前限 >= 1.0) or (后限 >= 8 and 后限 - 前限 >= 5):
        问题.append(("WARN", "限定词密度翻倍：改稿可能把断言改成了「可能/似乎」式防御性表述（悬疑第一人称的合理不确定除外），定位高密度段落人工判定，确属模糊化恢复具体说法"))
    elif 后限 - 前限 >= 1.0:
        问题.append(("WARN", "限定词密度明显上升：抽查新增限定词处是否模糊化"))
    if 前字 >= 500 and 后字 < 前字 * 0.85:
        问题.append(("WARN", f"篇幅缩水 {(1 - 后字 / 前字) * 100:.0f}%：核是定向压缩还是信息被删（压缩篇须重跑全套 QC 并复核卡点）"))

    blocks = [m for lv, m in 问题 if lv == "BLOCK"]
    for lv, m in 问题:
        print(f"[{lv}] {m}")
    if blocks:
        print(f"\n结论：BLOCK —— 改稿造成信息流失 {len(blocks)} 项，恢复具体信息后重跑。")
        return 1
    print("\n结论：PASS —— 未检出数字丢失与防御性模糊化（WARN 项人工过目）。")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
