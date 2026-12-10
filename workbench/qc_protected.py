# qc_protected.py — 受保护片段校验（迭代第1轮 2026-12-11，借鉴 whh110112/human-writing-skills 的 verify_protected_content，MIT）
# 用途：改稿/压缩/续写后，核对「不许被改掉的原文」是否逐字存活：导语原话、关键台词、账本数字、原样出现的原话。
# 与 qc_check 的分工：qc_check 查禁用词与等式；本脚本查「该留下的有没有被改没」。
# -*- coding: utf-8 -*-
"""受保护片段校验：清单里的每一条都必须在正文中原样出现（忽略空白差异）。

用法：python3 qc_protected.py 正文.md 受保护清单.md
清单格式（一行一条，# 开头为注释，空行跳过）：
  普通行            逐字短语，如一句关键台词
  NUM:600           数字串必须出现（阿拉伯或中文数字均可，按原样字符串匹配）
  NUM:600x2         数字串至少出现 2 次
退出码：全部通过 0；有任何一条未存活 1（可直接接门禁流水线）。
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


标点归一 = str.maketrans({
    ",": "，", ".": "。", "?": "？", "!": "！", ":": "：", ";": "；",
    "(": "（", ")": "）", '"': "”", "'": "’",
})


def 去空白(s: str) -> str:
    # 忽略空白与全半角差异，但保留标点种类（。改？必须判 FAIL，千问审查 2026-12-11）
    return re.sub(r"\s+", "", s).translate(标点归一)


def 汉字序位(去空白文本: str, 位置: int) -> int:
    """位置之前有多少个汉字，用于报告大致出现在全文第几字。"""
    return len(汉字.findall(去空白文本[:位置]))


def 读清单(路径: str) -> list[tuple[str, str, int]]:
    """返回 [(类型, 内容, 最少次数)]，类型为 PHRASE 或 NUM。"""
    条目 = []
    for 行 in 读文本(路径).splitlines():
        s = 行.strip()
        if not s or s.startswith("#") or s.startswith(">"):
            continue
        s = re.sub(r"^(?:[-*•]|\d+[.、．)）])\s*", "", s).strip()
        if not s:
            continue
        m = re.match(r"^NUM\s*[:：]\s*(.+?)(?:\s*[x×]\s*(\d+))?$", s, re.IGNORECASE)
        if m:
            条目.append(("NUM", m.group(1).strip(), int(m.group(2) or 1)))
        else:
            条目.append(("PHRASE", s.strip("“”\"'「」"), 1))
    return 条目


def main(正文路径: str, 清单路径: str) -> int:
    正文 = 去空白(读文本(正文路径))
    总汉字 = len(汉字.findall(正文))
    条目 = 读清单(清单路径)
    if not 条目:
        print("受保护清单是空的：没有可校验的条目。先在合同里写受保护片段清单。")
        return 1

    失败 = 0
    print(f"正文汉字数：{总汉字}；受保护条目：{len(条目)}")
    for i, (类型, 内容, 最少) in enumerate(条目, 1):
        目标 = 去空白(内容)
        次数 = 正文.count(目标) if 目标 else 0
        if 次数 >= 最少:
            位置 = 正文.find(目标)
            序 = 汉字序位(正文, 位置)
            占比 = f"{序 / max(总汉字, 1):.0%}" if 总汉字 else "-"
            print(f"  [PASS] #{i} {类型}「{内容}」出现 {次数} 次，首次约在第 {序} 汉字（{占比}）")
        else:
            失败 += 1
            print(f"  [FAIL] #{i} {类型}「{内容}」需要 ≥{最少} 次，实际 {次数} 次 —— 被改写/删除/数字被改动，须恢复原文或走变更单")

    if 失败:
        print(f"\n结论：BLOCK —— {失败}/{len(条目)} 条受保护片段未存活。改稿后必须重跑本脚本。")
        return 1
    print("\n结论：PASS —— 受保护片段全部存活。")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 3:
        sys.exit("用法：python3 qc_protected.py 正文.md 受保护清单.md")
    sys.exit(main(sys.argv[1], sys.argv[2]))
