# qc_assert.py — 合同断言核对（迭代第1轮 2026-12-11，借鉴 legomb/story-test 的自然语言断言+严格模式，MIT）
# 用途：把合同里的「必须成立的事」写成断言清单，先写检查再动笔；定稿时逐条核对。
# 可确定性核对的断言由本脚本判定并给出位置证据；语义断言列为 MANUAL，交审查模型逐条引原文判定。
# -*- coding: utf-8 -*-
"""合同断言核对：逐条输出 PASS / FAIL / MANUAL。

用法：python3 qc_assert.py 正文.md 断言清单.md
断言格式（一行一条，# 开头为注释，空行跳过；字段用 | 分隔）：
  BEFORE   | A | B | 说明     A 首次出现必须早于 B（例：钥匙在打开地窖之前被提到）
  NOTBEFORE| A | B | 说明     A 不得出现在 B 之前（例：真相关键词不得在付费点标记之前揭晓）
  WITHIN   | 关键词 | 1500 | 说明   关键词必须出现在前 1500 汉字内（例：主角目标在第一节结尾前说清）
  COUNT    | 关键词 | >=2 | 说明    关键词出现次数须满足比较（>=、<=、==）
  ABSENT   | 关键词 | 说明     关键词不得出现（例：工程词/未到回收时机的真相）
  SEMANTIC | 说明             语义断言，脚本无法判定，列入 MANUAL 交审查模型引原文核对
  不带 | 的行也按 SEMANTIC 处理。
退出码：确定性断言全部通过 0；有 FAIL 为 1。MANUAL 不影响退出码，但定稿前必须人工/模型清零。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

汉字 = re.compile(r"[一-鿿]")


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


def 去空白(s: str) -> str:
    return re.sub(r"\s+", "", s)


def 汉字序位(去空白文本: str, 位置: int) -> int:
    return len(汉字.findall(去空白文本[:位置]))


def 片段(去空白文本: str, 位置: int, 长: int = 24) -> str:
    起 = max(0, 位置 - 6)
    return 去空白文本[起:位置 + 长]


def 读断言(路径: str) -> list[list[str]]:
    断言 = []
    for 行 in 读文本(路径).splitlines():
        s = 行.strip()
        if not s or s.startswith("#") or s.startswith(">"):
            continue
        s = re.sub(r"^(?:[-*•]|\d+[.、．)）])\s*", "", s).strip()
        if s:
            # 字段分隔符为「空格|空格」，正则里的 |（如 re:尸体|遗体）不带空格，不会被误切
            断言.append([p.strip() for p in re.split(r"\s\|\s", s)])
    return 断言


def 找位置(正文: str, 词: str) -> int:
    """词以 re: 开头按正则找（防同义词绕过，如 re:尸体|遗体|尸身），否则逐字找。"""
    if 词.startswith("re:"):
        m = re.search(词[3:], 正文)
        return m.start() if m else -1
    return 正文.find(去空白(词))


def 数次数(正文: str, 词: str) -> int:
    if 词.startswith("re:"):
        return len(re.findall(词[3:], 正文))
    return 正文.count(去空白(词))


def 判定(正文: str, 总汉字: int, 字段: list[str]) -> tuple[str, str]:
    """返回 (状态, 证据说明)。"""
    类型 = 字段[0].upper() if 字段 else ""
    说明 = 字段[-1] if len(字段) > 1 else 字段[0]

    if 类型 in ("SEMANTIC", "语义") or len(字段) == 1:
        return "MANUAL", f"语义断言待审查模型引原文核对：{说明}"

    if 类型 == "BEFORE" and len(字段) >= 3:
        pa, pb = 找位置(正文, 字段[1]), 找位置(正文, 字段[2])
        if pa < 0:
            return "FAIL", f"「{字段[1]}」未出现，无法满足先于「{字段[2]}」：{说明}"
        if pb < 0:
            return "FAIL", f"「{字段[2]}」未出现：{说明}"
        if pa < pb:
            return "PASS", f"「{字段[1]}」在第 {汉字序位(正文, pa)} 汉字，「{字段[2]}」在第 {汉字序位(正文, pb)} 汉字：{说明}"
        return "FAIL", f"顺序反了：「{字段[1]}」第 {汉字序位(正文, pa)} 汉字，「{字段[2]}」第 {汉字序位(正文, pb)} 汉字：{说明}"

    if 类型 == "NOTBEFORE" and len(字段) >= 3:
        pa, pb = 找位置(正文, 字段[1]), 找位置(正文, 字段[2])
        if pa < 0:
            return "PASS", f"「{字段[1]}」未出现，未提前揭晓：{说明}"
        if pb < 0:
            return "FAIL", f"界标「{字段[2]}」未出现，无法判定：{说明}"
        if pa >= pb:
            return "PASS", f"「{字段[1]}」首次出现在界标「{字段[2]}」之后（第 {汉字序位(正文, pa)} 汉字）：{说明}"
        return "FAIL", f"「{字段[1]}」在界标「{字段[2]}」之前就出现（第 {汉字序位(正文, pa)} 汉字），提前剧透：{说明}；证据：…{片段(正文, pa)}…"

    if 类型 == "WITHIN" and len(字段) >= 3:
        词 = 字段[1]
        try:
            限 = int(re.sub(r"\D", "", 字段[2]) or 0)
        except ValueError:
            return "FAIL", f"WITHIN 的字数限解析不了：{字段[2]}"
        p = 找位置(正文, 词)
        if p < 0:
            return "FAIL", f"「{字段[1]}」未出现：{说明}"
        序 = 汉字序位(正文, p)
        if 序 <= 限:
            return "PASS", f"「{字段[1]}」出现在第 {序} 汉字（限 {限}）：{说明}"
        return "FAIL", f"「{字段[1]}」出现在第 {序} 汉字，超过限 {限}：{说明}"

    if 类型 == "COUNT" and len(字段) >= 3:
        词 = 字段[1]
        m = re.match(r"^(>=|<=|==|>|<)\s*(\d+)$", 字段[2])
        if not m:
            return "FAIL", f"COUNT 比较式解析不了：{字段[2]}（应如 >=2）"
        op, n = m.group(1), int(m.group(2))
        c = 数次数(正文, 词)
        ok = {">=": c >= n, "<=": c <= n, "==": c == n, ">": c > n, "<": c < n}[op]
        return ("PASS" if ok else "FAIL"), f"「{字段[1]}」出现 {c} 次，要求 {op}{n}：{说明}"

    if 类型 == "ABSENT" and len(字段) >= 2:
        p = 找位置(正文, 字段[1])
        if p < 0:
            return "PASS", f"「{字段[1]}」未出现：{说明}"
        return "FAIL", f"「{字段[1]}」出现了（第 {汉字序位(正文, p)} 汉字）：{说明}；证据：…{片段(正文, p)}…"

    return "MANUAL", f"断言格式未识别，按语义断言处理：{' | '.join(字段)}"


def main(正文路径: str, 断言路径: str) -> int:
    正文 = 去空白(读文本(正文路径))
    总汉字 = len(汉字.findall(正文))
    断言 = 读断言(断言路径)
    if not 断言:
        print("断言清单是空的：先在合同里写断言清单（先写检查再动笔）。")
        return 1

    失败 = 手工 = 0
    print(f"正文汉字数：{总汉字}；断言：{len(断言)} 条")
    for i, 字段 in enumerate(断言, 1):
        状态, 证据 = 判定(正文, 总汉字, 字段)
        if 状态 == "FAIL":
            失败 += 1
        elif 状态 == "MANUAL":
            手工 += 1
        print(f"  [{状态}] #{i} {证据}")

    print(f"\n汇总：FAIL {失败}，MANUAL {手工}（须审查模型引原文逐条清零后才算定稿）。")
    if 失败:
        print("结论：BLOCK —— 确定性断言有失败项，修正后重跑。")
        return 1
    print("结论：确定性断言 PASS（MANUAL 项清零后整单才算通过）。")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 3:
        sys.exit("用法：python3 qc_assert.py 正文.md 断言清单.md")
    sys.exit(main(sys.argv[1], sys.argv[2]))
