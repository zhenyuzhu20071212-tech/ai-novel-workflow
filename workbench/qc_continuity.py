# qc_continuity.py — 连续性确定性校验（迭代第2轮，借鉴 story-skills continuity compiler 思路自写）
# 查四类「编译器式」硬矛盾：死人复活说话、人物提前知情、跨节重复段落、登记表陈旧；
# 可选查在场名单外人物开口。语义层矛盾仍归盲读/六域审稿，本脚本只做确定性判定。
# 用法：python3 qc_continuity.py 正文.md 连续性登记表.md
# 登记表格式见 13-连续性登记表模板.md（Markdown 表格或 DEAD/KNOWS/CAST 管道行均可）。
# 退出码：0=PASS/WARN，1=有 BLOCK。
# -*- coding: utf-8 -*-
from __future__ import annotations

import difflib
import re
import sys
from pathlib import Path

汉字 = re.compile(r"[一-鿿]")
章节标题 = re.compile(
    r"^\s*(?:#*\s*第\s*[一二三四五六七八九十百零\d]+\s*[场章回节](?:[\s｜|:：、.．\-—][^。]{0,40})?"
    r"|#{2,}\s*\S.{0,40}"
    r"|[（(][一二三四五六七八九十百零\d]+[）)]"
    r"|[一二三四五六七八九十百]+[、.．])\s*$"
)
一级标题分场 = re.compile(r"^\s*#\s*第\s*[一二三四五六七八九十百零\d]+\s*[场章回节]")
个位 = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
开口动词 = r"(?:说|道|问|喊|叫|笑|开口|低声|冷声|沉声|怒道|喃喃|嘟囔|答|应声)"
豁免词 = ["回忆", "生前", "照片", "遗像", "遗物", "梦里", "梦见", "幻觉", "当年", "从前", "录音", "遗书", "墓碑", "牌位"]
远程词 = ["电话", "微信", "听筒", "转述", "群聊", "语音", "视频通话", "免提"]
引号 = re.compile(r"「[^」\n]*」|“[^”\n]*”|『[^』\n]*』")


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


def 中文数(s: str):
    if "十" not in s:
        return 个位.get(s)
    前, _, 后 = s.partition("十")
    十位 = 个位.get(前) if 前 else 1
    零头 = 个位.get(后) if 后 else 0
    return None if 十位 is None or 零头 is None else 十位 * 10 + 零头


def 节号解析(s: str):
    s = s.strip().strip("第节场章回 ")
    if s.isdigit():
        return int(s)
    return 中文数(s)


def 数字标记(行):
    """裸数字节标记（2 / 1. / 三），须孤立成行且数值严格递增（步长1），返回 {行下标: 节号}。
    首节常无标记、标记从 2 起的真实合集也认（节前内容即第1节）。"""
    候 = []
    for i, l in enumerate(行):
        m = re.fullmatch(r"\s*(\d{1,3})[.．]?\s*", l)
        if m:
            候.append((i, int(m.group(1))))
            continue
        m = re.fullmatch(r"\s*([一二三四五六七八九十]{1,3})[.．、]?\s*", l)
        if m and 中文数(m.group(1)):
            候.append((i, 中文数(m.group(1))))
    if len(候) < 2:
        return {}
    值 = [n for _, n in 候]
    if all(值[k + 1] == 值[k] + 1 for k in range(len(值) - 1)) and 值[0] in (1, 2):
        return dict(候)
    return {}


def 标题节号(标题: str):
    m = re.search(r"第\s*([一二三四五六七八九十百零\d]+)\s*[场章回节]", 标题)
    if m:
        return 节号解析(m.group(1))
    m = re.match(r"[（(]([一二三四五六七八九十百零\d]+)[）)]", 标题)
    if m:
        return 节号解析(m.group(1))
    m = re.match(r"([一二三四五六七八九十百]+)[、.．]", 标题)
    if m:
        return 节号解析(m.group(1))
    return None


def 分节(文本: str):
    """返回 [(节号, 标题, [(行号, 行文), ...]), ...]。节号优先取标记显式数值，
    无显式数值时按顺序递增；首个标记为 1 时其前内容记节号 0（节前）。"""
    行 = 文本.splitlines()
    数字行 = 数字标记(行)
    原始 = []  # (显式节号或None, 标题, 内容)
    显式, 标题, 内容 = None, "（节前内容）", []
    for i, l in enumerate(行, start=1):
        if re.match(r"^\s*#\s+", l) and not 一级标题分场.match(l):
            continue
        if (i - 1) in 数字行:
            原始.append((显式, 标题, 内容))
            显式, 标题, 内容 = 数字行[i - 1], f"第{数字行[i-1]}节", []
        elif 章节标题.match(l):
            原始.append((显式, 标题, 内容))
            标题 = l.strip().lstrip("#").strip()
            显式, 内容 = 标题节号(标题), []
        else:
            内容.append((i, l))
    原始.append((显式, 标题, 内容))
    原始 = [(e, t, c) for e, t, c in 原始 if 数汉字("\n".join(x for _, x in c)) > 0]
    节表, 上一 = [], 0
    for idx, (e, t, c) in enumerate(原始):
        if e is not None:
            号 = e
        elif idx == 0 and len(原始) > 1 and 原始[1][0] == 1:
            号 = 0
        elif idx == 0 and len(原始) > 1 and 原始[1][0] == 2:
            号 = 1
        else:
            号 = 上一 + 1
        节表.append((号, t, c))
        上一 = 号
    return 节表


def 解析登记表(文本: str):
    死表, 知情表, 在场表 = [], [], {}
    复沓豁免 = []
    最近更新 = None
    当前域 = ""
    for raw in 文本.splitlines():
        l = raw.strip()
        if l.startswith("#"):
            当前域 = l
            continue
        m = re.search(r"最近更新节号\s*[:：]?\s*(\d+)", l)
        if m:
            最近更新 = int(m.group(1))
        m = re.search(r"复沓豁免\s*[:：]\s*(\S+)", l)
        if m:
            复沓豁免.append(m.group(1))
        # 管道行格式：DEAD | 名 | 节号 ; KNOWS | 名 | 关键词 | 节号 ; CAST | 节号 | 名1,名2
        if "|" in l and not l.startswith("|"):
            段 = [x.strip() for x in l.split("|")]
            if 段[0].upper() == "DEAD" and len(段) >= 3 and 节号解析(段[2]):
                死表.append((段[1], 节号解析(段[2])))
            elif 段[0].upper() == "KNOWS" and len(段) >= 4 and 节号解析(段[3]):
                知情表.append((段[1], 段[2], 节号解析(段[3])))
            elif 段[0].upper() == "CAST" and len(段) >= 3 and 节号解析(段[1]):
                在场表[节号解析(段[1])] = [x.strip() for x in re.split(r"[,，、]", 段[2]) if x.strip()]
            continue
        # Markdown 表格行
        if l.startswith("|") and "---" not in l:
            格 = [x.strip() for x in l.strip("|").split("|")]
            if not 格 or 格[0] in ("人物", "节号", "编号"):
                continue
            if "生死" in 当前域 and len(格) >= 3:
                n = 节号解析(格[2])
                if n and ("死" in 格[1] or "亡" in 格[1]):
                    死表.append((格[0], n))
            elif "知情" in 当前域 and len(格) >= 3:
                n = 节号解析(格[2])
                if n:
                    知情表.append((格[0], 格[1], n))
            elif "在场" in 当前域 and len(格) >= 2:
                n = 节号解析(格[0])
                if n:
                    在场表[n] = [x.strip() for x in re.split(r"[,，、]", 格[1]) if x.strip()]
    return 死表, 知情表, 在场表, 最近更新, 复沓豁免


def 段落清单(节表):
    """[(节号, 行号, 段文), ...]，段=非空行（短篇一段一行惯例）。"""
    出 = []
    for 节号, _标题, 内容 in 节表:
        for 行号, l in 内容:
            s = l.strip()
            if s and not s.startswith("#") and not s.startswith(">"):
                出.append((节号, 行号, s))
    return 出


def 归一化(s: str) -> str:
    return "".join(汉字.findall(s))


def 查重复段落(段落, 复沓豁免=()):
    问题 = []
    长段 = [(n, ln, s, 归一化(s)) for n, ln, s in 段落 if 数汉字(s) >= 20]
    已报 = set()
    for i in range(len(长段)):
        for j in range(i + 1, len(长段)):
            n1, ln1, _s1, a = 长段[i]
            n2, ln2, _s2, b = 长段[j]
            if a == b:
                if any(a.startswith(归一化(x)) or 归一化(x) in a[:30] for x in 复沓豁免):
                    问题.append(("WARN", f"重复段落（已登记复沓豁免）：第{n1}节第{ln1}行 与 第{n2}节第{ln2}行——豁免理由见登记表，人工确认仍成立"))
                else:
                    问题.append(("BLOCK", f"重复段落：第{n1}节第{ln1}行 与 第{n2}节第{ln2}行 整段重复（{len(a)} 汉字）——续写粘贴事故；有意复沓/首尾呼应在登记表写「复沓豁免：<段首>」降 WARN"))
                已报.add((i, j))
            elif abs(len(a) - len(b)) <= max(8, len(a) // 5):
                r = difflib.SequenceMatcher(None, a, b).ratio()
                if r >= 0.92:
                    问题.append(("WARN", f"近重复段落：第{n1}节第{ln1}行 与 第{n2}节第{ln2}行 相似度 {r:.2f}——查是否续写复读"))
    return 问题


def 查死人(段落, 死表):
    问题 = []
    for 名, 死节 in 死表:
        开口 = re.compile(re.escape(名) + r"[^，。「」“”]{0,6}" + 开口动词)
        for 节号, 行号, s in 段落:
            if 节号 <= 死节 or 名 not in s:
                continue
            有豁免 = any(w in s for w in 豁免词)
            if 开口.search(s) and not 有豁免:
                问题.append(("BLOCK", f"死人开口：{名} 已登记第{死节}节死亡，却在第{节号}节第{行号}行开口/行动：「{s[:40]}…」"))
            elif 开口.search(s) and 有豁免:
                问题.append(("WARN", f"死人开口（带豁免词）：{名} 在第{节号}节第{行号}行开口且同段有回忆/生前类词——人工确认是回忆/遗言/书信场景，塞词绕过不算豁免"))
            elif not 有豁免:
                问题.append(("WARN", f"死人提及：{名}（第{死节}节死亡）在第{节号}节第{行号}行被提及，人工确认是回忆/转述而非复活"))
    return 问题


def 查知情(段落, 知情表):
    问题 = []
    for 名, 词, 知节 in 知情表:
        for 节号, 行号, s in 段落:
            if 节号 < 知节 and 名 in s and 词 in s:
                if 引号.search(s):
                    问题.append(("BLOCK", f"提前知情：{名} 应在第{知节}节才获知「{词}」，却在第{节号}节第{行号}行台词段已用上：「{s[:40]}…」"))
                else:
                    问题.append(("WARN", f"提前知情嫌疑：{名} 应在第{知节}节才获知「{词}」，第{节号}节第{行号}行叙述同段共现——人工裁决是叙述交代/误解/话题带过还是人物已用上，裁决结果记入校订记录"))
    return 问题


def 查在场(段落, 在场表, 全部人物):
    问题 = []
    for 节号, 名单 in sorted(在场表.items()):
        for 名 in 全部人物:
            if 名 in 名单:
                continue
            开口 = re.compile(re.escape(名) + r"[^，。「」“”]{0,6}" + 开口动词)
            for n, 行号, s in 段落:
                if n == 节号 and 开口.search(s) and not any(w in s for w in 远程词):
                    问题.append(("WARN", f"不在场开口：第{节号}节在场名单无 {名}，却在第{行号}行开口：「{s[:40]}…」——查在场名单漏登还是人物瞬移"))
    return 问题


def main() -> int:
    if len(sys.argv) < 3:
        print("用法：python3 qc_continuity.py 正文.md 连续性登记表.md")
        return 2
    节表 = 分节(读文本(sys.argv[1]))
    死表, 知情表, 在场表, 最近更新, 复沓豁免 = 解析登记表(读文本(sys.argv[2]))
    段落 = 段落清单(节表)
    总节 = 节表[-1][0] if 节表 else 0
    print(f"分节：共 {总节} 节；登记：生死 {len(死表)} 条、知情 {len(知情表)} 条、在场 {len(在场表)} 节、最近更新节号 {最近更新}")
    if 总节 <= 1:
        print("[WARN] 正文未检出分节标记，节号类检查退化为全文一节——请按 1./2./3. 或 第X节 分节后再跑")
    if not (死表 or 知情表 or 在场表):
        print("[WARN] 登记表为空：只跑重复段落检查。生死/知情/在场登记后本脚本才有判定力")

    全部人物 = sorted({名 for 名, _ in 死表} | {名 for 名, _, _ in 知情表} | {名 for 名单 in 在场表.values() for 名 in 名单})
    问题 = []
    问题 += 查重复段落(段落, 复沓豁免)
    问题 += 查死人(段落, 死表)
    问题 += 查知情(段落, 知情表)
    问题 += 查在场(段落, 在场表, 全部人物)
    if 最近更新 is not None and 最近更新 < 总节:
        后段人物 = {名 for 名 in 全部人物 if any(n > 最近更新 and 名 in s for n, _ln, s in 段落)}
        if 后段人物:
            问题.append(("WARN", f"登记陈旧：登记表最近更新到第{最近更新}节，正文已写到第{总节}节，{'、'.join(sorted(后段人物))} 在更新点之后仍有戏份——先补登记再定稿"))

    blocks = [m for lv, m in 问题 if lv == "BLOCK"]
    warns = [m for lv, m in 问题 if lv == "WARN"]
    for m in blocks:
        print(f"[BLOCK] {m}")
    for m in warns:
        print(f"[WARN] {m}")
    if blocks:
        print(f"\n结论：BLOCK —— {len(blocks)} 处确定性连续性矛盾，修复或走变更单更新登记表后重跑。")
        return 1
    print(f"\n结论：PASS —— 无确定性连续性矛盾（WARN {len(warns)} 条须人工过目）。语义层矛盾仍归盲读与六域审稿。")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
