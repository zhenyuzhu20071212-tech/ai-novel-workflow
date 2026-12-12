# qc_continuity.py — 连续性确定性校验（迭代第2轮，借鉴 story-skills continuity compiler 思路自写）
# 查四类「编译器式」硬矛盾：死人复活说话、人物提前知情、跨节重复段落、登记表陈旧；
# 可选查在场名单外人物开口。语义层矛盾仍归盲读/六域审稿，本脚本只做确定性判定。
# 迭代第3轮增补（借鉴 NovelOS/Writing Workbench 的物件状态与休眠线索检查、story-skills 覆盖率报告）：
# 物件丢失/损毁/封存后无交代再被使用、线索休眠超允许间隔、覆盖不足结论。
# 第3轮双审裁决（WorkBuddy 补审 7.4/10）Blocker 修复：
# B1 覆盖不足建模为独立结论 COVERAGE_HOLD（非 WARN、不可申诉推进、打包拦截）；
# B2 物件登记上限 5 件：BLOCK 类不占上限、超限整表打回不截断（全部物件照查）；
# B3 覆盖确认绑定篇目+正文哈希+时间戳，校验器验算；覆盖率由分节解析独立核算，不认自报。
# 用法：python3 qc_continuity.py 正文.md 连续性登记表.md
#       python3 qc_continuity.py --make-confirmation 正文.md 篇目名   # 生成绑定式覆盖确认行
# 登记表格式见 13-连续性登记表模板.md（Markdown 表格或 DEAD/KNOWS/CAST 管道行均可）。
# 结论与退出码：0=PASS，1=BLOCK，3=COVERAGE_HOLD（覆盖不足，未判定），2=用法错误。
# COVERAGE_HOLD 裁决路径：总控无权豁免/申诉推进；唯一出路是补分节、补登记或写有效覆盖确认后重跑至 PASS/BLOCK；
# 投稿打包（export_pack）遇 COVERAGE_HOLD 必须拦截，不得导出投稿包。
# -*- coding: utf-8 -*-
from __future__ import annotations

import difflib
import hashlib
import re
import sys
from datetime import datetime, timedelta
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
物件终局状态 = ("丢失", "损毁", "烧毁", "封存", "被夺", "沉底")
物件豁免词 = ["回忆", "照片", "残骸", "碎片", "灰烬", "找回", "寻回", "修复", "修好", "仿制", "赝品", "听说", "传闻", "梦里", "遗物", "当年", "从前"]
物件使用词 = ["拿起", "握住", "握着", "戴上", "戴着", "打开", "掏出", "递给", "举起", "拔出", "取出", "翻开", "点燃", "挥动", "攥着", "抱着"]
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
    物件表, 线索表 = [], []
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
            elif 段[0].upper() == "ITEM" and len(段) >= 4 and 节号解析(段[3]):
                物件表.append((段[1], 段[2], 节号解析(段[3])))
            elif 段[0].upper() == "THREAD" and len(段) >= 4 and 节号解析(段[2]):
                线索表.append((段[1], 节号解析(段[2]), 节号解析(段[3]) or 3, 段[4] if len(段) >= 5 else ""))
            continue
        # Markdown 表格行
        if l.startswith("|") and "---" not in l:
            格 = [x.strip() for x in l.strip("|").split("|")]
            if not 格 or 格[0] in ("人物", "节号", "编号", "物件", "线索"):
                continue
            if "物件" in 当前域 and len(格) >= 3:
                n = 节号解析(格[2])
                if n and any(w in 格[1] for w in 物件终局状态):
                    物件表.append((格[0], 格[1], n))
            elif "线索" in 当前域 and len(格) >= 3:
                n = 节号解析(格[1])
                if n:
                    线索表.append((格[0], n, 节号解析(格[2]) or 3, 格[3] if len(格) >= 4 else ""))
            elif "生死" in 当前域 and len(格) >= 3:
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
    return 死表, 知情表, 在场表, 最近更新, 复沓豁免, 物件表, 线索表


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


def 查物件(段落, 物件表):
    """迭代第3轮：物件登记为丢失/损毁/封存等终局状态后，后节无交代再被拿起/使用 = BLOCK；
    带找回/残骸/回忆等交代词降 WARN 人工确认（塞词不算豁免，与死人开口同口径）；仅提及 = WARN。"""
    问题 = []
    for 名, 状态, 变节 in 物件表:
        for 节号, 行号, s in 段落:
            if 节号 <= 变节 or 名 not in s:
                continue
            有交代 = any(w in s for w in 物件豁免词)
            在使用 = any(w in s for w in 物件使用词)
            # 否定/试图前缀（迭代第3轮千问 Major 修复）：「无法拿起/试图打开/想拿起」不是实物再现，降 WARN
            否定使用 = 在使用 and any(
                re.search(r"(无法|不能|没能|未能|试图|想要|想|欲|差点)[^，。]{0,4}" + re.escape(w), s)
                for w in 物件使用词 if w in s)
            if 在使用 and 否定使用 and not 有交代:
                问题.append(("WARN", f"物件再现（否定/试图语境）：{名}（第{变节}节{状态}）在第{节号}节第{行号}行以无法/试图类语境出现——人工确认未实际使用"))
            elif 在使用 and not 有交代:
                问题.append(("BLOCK", f"物件复活：{名} 已登记第{变节}节{状态}，却在第{节号}节第{行号}行被使用：「{s[:40]}…」——补找回/修复交代并更新登记，或改文"))
            elif 在使用 and 有交代:
                问题.append(("WARN", f"物件再现（带交代词）：{名}（第{变节}节{状态}）在第{节号}节第{行号}行被使用且同段有找回/残骸类词——人工确认交代成立并更新登记状态"))
            elif not 有交代:
                问题.append(("WARN", f"物件提及：{名}（第{变节}节{状态}）在第{节号}节第{行号}行被提及，人工确认是追忆/传闻而非实物再现"))
    return 问题


def 查线索休眠(线索表, 总节):
    """迭代第3轮：支线/线索超过允许间隔未推进 = WARN（有意休眠须在登记表状态列明示，
    已回收不报）。与承诺账本分工：承诺账本管读者期待兑现（超期 BLOCK），本查管支线存在感。"""
    问题 = []
    for 名, 最近推进, 允许间隔, 状态 in 线索表:
        if any(w in 状态 for w in ("已回收", "有意休眠", "已完结")):
            continue
        间隔 = 总节 - 最近推进
        if 间隔 > 允许间隔:
            问题.append(("WARN", f"线索休眠：{名} 最近推进在第{最近推进}节，已 {间隔} 节未推进（允许间隔 {允许间隔} 节）——推进、回收，或在登记表标「有意休眠」并写理由"))
    return 问题


def 正文哈希(文本: str) -> str:
    """正文指纹：只取汉字序列的 sha256 前 12 位（标点/排版改动不失效，正文实质改动即失效）。"""
    return hashlib.sha256("".join(汉字.findall(文本)).encode("utf-8")).hexdigest()[:12]


def 验覆盖确认(登记文本: str, 正文文本: str, 正文路径: str):
    """B3：覆盖确认须绑定篇目+正文哈希+时间戳，防明文口令复制复用。
    合法格式：覆盖确认：已核确实无登记项｜篇目：<名>｜哈希：<12位>｜时间：YYYY-MM-DD HH:MM
    返回 (是否有效, 说明)。旧式无绑定口令一律无效。"""
    m = re.search(r"覆盖确认[：:]\s*已核确实无登记项\s*[｜|]\s*篇目[：:]\s*([^｜|\n]+?)\s*[｜|]\s*哈希[：:]\s*([0-9a-fA-F]{12})\s*[｜|]\s*时间[：:]\s*(\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2})", 登记文本)
    if not m:
        if "覆盖确认" in 登记文本:
            return False, "覆盖确认存在但未绑定篇目/哈希/时间戳（旧式明文口令已作废），用 --make-confirmation 重新生成"
        return False, "无覆盖确认"
    篇目, 哈希, 时间 = m.group(1).strip(), m.group(2).lower(), m.group(3)
    if 哈希 != 正文哈希(正文文本):
        return False, f"覆盖确认哈希与当前正文不符（确认绑定 {哈希}，正文实际 {正文哈希(正文文本)}）——疑似复用旧篇确认或正文已改，重新核查后生成"
    文件名 = Path(正文路径).stem
    if 篇目 not in 正文文本[:200] and 篇目 not in 文件名 and 文件名 not in 篇目:
        return False, f"覆盖确认篇目「{篇目}」与正文标题/文件名不符——疑似串篇复用"
    try:
        t = datetime.strptime(时间.replace("T", " "), "%Y-%m-%d %H:%M")
    except ValueError:
        return False, "覆盖确认时间戳无法解析"
    if t > datetime.now() + timedelta(days=1):
        return False, "覆盖确认时间戳在未来，无效"
    return True, f"覆盖确认有效（篇目 {篇目}，哈希 {哈希}，{时间}）"


def main() -> int:
    if len(sys.argv) >= 2 and sys.argv[1] == "--make-confirmation":
        if len(sys.argv) < 4:
            print("用法：python3 qc_continuity.py --make-confirmation 正文.md 篇目名")
            return 2
        文本 = 读文本(sys.argv[2])
        print(f"覆盖确认：已核确实无登记项｜篇目：{sys.argv[3]}｜哈希：{正文哈希(文本)}｜时间：{datetime.now():%Y-%m-%d %H:%M}")
        return 0
    if len(sys.argv) < 3:
        print("用法：python3 qc_continuity.py 正文.md 连续性登记表.md")
        return 2
    正文文本 = 读文本(sys.argv[1])
    节表 = 分节(正文文本)
    登记文本 = 读文本(sys.argv[2])
    死表, 知情表, 在场表, 最近更新, 复沓豁免, 物件表, 线索表 = 解析登记表(登记文本)
    # 覆盖确认（B3 绑定式）：登记为空时须有绑定篇目+哈希+时间戳的有效确认才算「确实没有」。
    有覆盖确认, 确认说明 = 验覆盖确认(登记文本, 正文文本, sys.argv[1])
    段落 = 段落清单(节表)
    总节 = 节表[-1][0] if 节表 else 0
    # 覆盖率报告（B3）：覆盖数字由本脚本分节解析与登记表解析独立核算；
    # 登记表内任何自报覆盖率/自报节数一律忽略，不参与判定。
    覆盖不足 = 总节 <= 1 or (not (死表 or 知情表 or 在场表 or 物件表 or 线索表) and not 有覆盖确认)
    print(f"覆盖（脚本独立核算）：正文解析 {len(节表)} 节（末节号 {总节}）、{len(段落)} 段；登记：生死 {len(死表)} 条、知情 {len(知情表)} 条、在场 {len(在场表)} 节、物件 {len(物件表)} 条、线索 {len(线索表)} 条、最近更新节号 {最近更新}")
    if re.search(r"覆盖率\s*[:：]?\s*\d+\s*%", 登记文本):
        print("[覆盖] 登记表含自报覆盖率，已忽略——覆盖只认脚本解析结果（B3）")
    if 总节 <= 1:
        print("[COVERAGE_HOLD] 正文未检出分节标记，节号类检查无法判定——请按 1./2./3. 或 第X节 分节后再跑")
    if not (死表 or 知情表 or 在场表 or 物件表 or 线索表):
        if 有覆盖确认:
            print(f"[覆盖确认] {确认说明}——登记为空按确实没有处理，结论可为 PASS；确认不实由总控负责")
        else:
            print(f"[COVERAGE_HOLD] 登记表为空且{确认说明}：只跑重复段落检查，结论为 COVERAGE_HOLD（未判定）。确实无登记项时用 --make-confirmation 生成绑定确认行写入登记表")

    全部人物 = sorted({名 for 名, _ in 死表} | {名 for 名, _, _ in 知情表} | {名 for 名单 in 在场表.values() for 名 in 名单})
    问题 = []
    问题 += 查重复段落(段落, 复沓豁免)
    问题 += 查死人(段落, 死表)
    问题 += 查知情(段落, 知情表)
    问题 += 查在场(段落, 在场表, 全部人物)
    物件问题 = 查物件(段落, 物件表)
    问题 += 物件问题
    # B2 物件登记上限 5 件：全部物件照查不截断（滚动覆盖挤出早期 BLOCK 的后门封死）；
    # 已产出 BLOCK 的物件不占上限；非 BLOCK 类物件超过 5 件 = 登记表整表打回瘦身（BLOCK 级处置）。
    if len(物件表) > 5:
        有block物件 = {名 for 名, _状态, _节 in 物件表
                       if any(lv == "BLOCK" and m.startswith(f"物件复活：{名} ") for lv, m in 物件问题)}
        非block数 = len(物件表) - len(有block物件)
        if 非block数 > 5:
            问题.append(("BLOCK", f"物件登记超限打回：登记 {len(物件表)} 件，其中非 BLOCK 类 {非block数} 件超过上限 5 件（BLOCK 类 {len(有block物件)} 件不占上限）——整表打回，只保留关键信物/证物 ≤5 件后重跑；超限不截断、全部物件已照查"))
        else:
            问题.append(("WARN", f"物件登记 {len(物件表)} 件超过名义上限 5 件，但超额部分均为 BLOCK 类（不占上限）——先修 BLOCK，登记表瘦身至 ≤5 件后再定稿"))
    问题 += 查线索休眠(线索表, 总节)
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
    if 覆盖不足:
        # B1：COVERAGE_HOLD 是独立结论（未判定），不是 WARN——不可申诉推进、不可作放行依据、
        # 投稿打包必须拦截；总控裁决路径只有补覆盖后重跑至 PASS/BLOCK，无豁免通道。
        print(f"\n结论：COVERAGE_HOLD —— 覆盖不足，本篇连续性未判定（不是 WARN、不可申诉推进、不得打包投稿）；补分节/登记或有效覆盖确认后重跑（WARN {len(warns)} 条）。")
        return 3
    print(f"\n结论：PASS —— 无确定性连续性矛盾（WARN {len(warns)} 条须人工过目）。语义层矛盾仍归盲读与六域审稿。")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
