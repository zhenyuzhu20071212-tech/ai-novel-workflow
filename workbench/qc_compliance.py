# qc_compliance.py — 投稿前平台合规四检闸（迭代第1轮·抖音猎取卡17，来源：番茄发文前四检查）
# 四检：1敏感词扫描（词表 敏感词表.md，可维护）2人称一致性信号 3标点配对 4工程词/占位符残留。
# 逻辑通读的语义部分仍由盲读/六域审稿承担，本脚本只做确定性检查，不冒充通读。
# -*- coding: utf-8 -*-
"""投稿合规四检：export_pack 导出前运行，任一 BLOCK 不许导出。

用法：python3 qc_compliance.py 正文.md [敏感词表.md]
敏感词表缺省在正文同目录或脚本同目录找 敏感词表.md（一行一词，# 注释）。
退出码：有 BLOCK 为 1，否则 0。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

汉字 = re.compile(r"[一-鿿]")
工程词 = ["第X章", "上一章", "本章", "前文", "后文", "伏笔", "细纲", "读者", "TODO", "待补", "XXX", "【", "】"]


def 读文本(路径: Path) -> str:
    数据 = 路径.read_bytes()
    for 编码 in ("utf-8-sig", "gb18030"):
        try:
            return 数据.decode(编码)
        except UnicodeDecodeError:
            continue
    sys.exit(f"认不出编码：{路径}")


def 找词表(正文: Path, 指定: str | None) -> Path | None:
    if 指定:
        return Path(指定)
    for 候选 in (正文.parent / "敏感词表.md", Path(__file__).parent / "敏感词表.md"):
        if 候选.is_file():
            return 候选
    return None


def main(正文路径: str, 词表路径: str | None) -> int:
    正文文件 = Path(正文路径)
    文本 = 读文本(正文文件)
    问题 = []

    # 1 敏感词（词表行可写「词|豁免上下文」：命中处 ±50 字内有豁免上下文则不算，防误伤历史题材）
    词表 = 找词表(正文文件, 词表路径)
    if 词表 and 词表.is_file():
        词集 = []
        for l in 读文本(词表).splitlines():
            s = l.strip().lstrip("-*• ")
            if s and not s.startswith("#"):
                词, _, 豁免 = s.partition("|")
                词集.append((词.strip(), 豁免.strip()))
        命中 = []
        for w, 豁免 in 词集:
            if not w or w not in 文本:
                continue
            有效 = 0
            起 = 0
            while True:
                p = 文本.find(w, 起)
                if p < 0:
                    break
                if not (豁免 and 豁免 in 文本[max(0, p - 50):p + len(w) + 50]):
                    有效 += 1
                起 = p + len(w)
            if 有效:
                命中.append((w, 有效))
        if 命中:
            问题.append(f"敏感词命中：{'、'.join(f'{w}×{c}' for w, c in 命中)}")
        else:
            print(f"1 敏感词：PASS（词表 {len(词集)} 词，0 有效命中）")
    else:
        问题.append("敏感词表缺失：先建 敏感词表.md 再跑合规闸（不许跳过）")

    # 2 人称信号：主导人称一致性（粗略扣除引号内对话）。强信号才 BLOCK，中等信号只 WARN 防内心独白误报。
    无对话 = re.sub(r"“[^”]*”|「[^」]*」|『[^』]*』", "", 文本)
    我 = 无对话.count("我")
    他她 = 无对话.count("他") + 无对话.count("她")
    if 我 >= 20 and 他她 > 我 * 3:
        问题.append(f"人称信号强异常：叙述中「我」×{我}、「他/她」×{他她}，疑似第一/第三人称混用，人工复核叙述段")
    elif 我 >= 20 and 他她 > 我 * 1.5:
        print(f"2 人称一致性：WARN（叙述「我」×{我}、「他/她」×{他她}，他她偏密，抽查叙述段有无混用，不阻断导出）")
    else:
        print(f"2 人称一致性：PASS（叙述「我」×{我}、「他/她」×{他她}，未见混用信号）")

    # 3 标点配对
    标点问题 = []
    for 左, 右, 名 in (("「", "」", "「」"), ("“", "”", "“”"), ("（", "）", "（）"), ("《", "》", "《》")):
        if 文本.count(左) != 文本.count(右):
            标点问题.append(f"{名} 不配对（{文本.count(左)} vs {文本.count(右)}）")
    if "。。" in 文本 or "！！" in 文本 or "？？" in 文本:
        标点问题.append("连续重复句末标点")
    if 标点问题:
        问题.append("标点：" + "；".join(标点问题))
    else:
        print("3 标点配对：PASS")

    # 4 工程词/占位符
    残留 = [(w, 文本.count(w)) for w in 工程词 if w in 文本]
    if 残留:
        问题.append(f"工程词/占位符残留：{'、'.join(f'{w}×{c}' for w, c in 残留)}")
    else:
        print("4 工程词残留：PASS")

    if 问题:
        print("\n结论：BLOCK —— 合规四检未过，不许导出投稿包：")
        for p in 问题:
            print(f"  - {p}")
        return 1
    print("\n结论：PASS —— 合规四检通过，可导出投稿包（语义逻辑通读仍以盲读/六域审稿结论为准）。")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) not in (2, 3):
        sys.exit("用法：python3 qc_compliance.py 正文.md [敏感词表.md]")
    sys.exit(main(sys.argv[1], sys.argv[2] if len(sys.argv) == 3 else None))
