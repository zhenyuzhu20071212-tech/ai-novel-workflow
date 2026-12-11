# qc_stats.py — adapted from asass-11/axu-short-story scripts/统计.py (MIT License)
# 正文统计：字数/分场节奏/套话/重复短语/照抄大纲检测。与 qc_check.py、qc_gate.py 组成三件套。
# -*- coding: utf-8 -*-
"""短篇正文统计，用来找可疑的地方，不是及格线。

用法：python 统计.py 正文.md [大纲.md] [--套话表 套话表.md]
给了大纲，会额外查正文有没有照抄大纲原话。
套话表不写的话，会在正文所在的文件夹和往上两层里找 套话表.md（正文在 作品库/NN_名/ 里时，
往上两层正好是项目根；不再往上，免得找到项目外面去），找不到就跳过。
套话表一行一条，可以用“- ”开头；“#”“>”开头的行和空行不算；
条目里的“……”表示中间隔着几个字（比如“不是……而是”）。
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import Counter
from pathlib import Path

# 直接说出情绪、或替读者下结论的词。扎堆出现才值得看。
情绪词 = [
    "愤怒", "心酸", "绝望", "狂喜", "震惊", "崩溃", "恐惧", "感动", "悲伤", "激动",
    "不寒而栗", "情真意切", "字字泣血", "令人心悸",
    "全场震惊", "全场哗然", "彻底慌了", "彻底崩溃",
]

# 中文 AI 写短篇极高频的动作/微表情模板词，扎堆出现容易显“流水线味”。
动作套话 = [
    "指节发白", "指尖发白", "喉结滚", "目光沉了沉", "眼神一冷", "眼底闪过",
    "瞳孔一缩", "瞳孔骤缩", "瞳孔地震", "呼吸一滞", "空气仿佛凝固",
    "一字一顿", "声音沙哑", "声音低沉", "嘴角勾起", "唇角勾起",
    "死死盯着", "倒吸一口凉气", "倒吸了一口凉气", "如遭雷击", "心头一震",
    "浑身一震", "微微一怔", "面色一沉", "脸色煞白",
]

比喻词 = ["仿佛", "如同", "宛如", "犹如", "好似", "宛若", "像是", "就像"]

作者备注标记 = [
    "【开写前】", "【正文】", "【写完对一下】",
    "待用户点头", "用户已点头", "已定的细节",
    "作者备注", "伏笔回收", "校验卡",
]

# AI 腔调句式模式库（迭代第1轮·抖音猎取卡9：从词级禁用升级到句式级）。
# 每条是正则，扎堆出现说明在用模板句式写人。密度报告定位重灾区，改写指令：删腔调词、改具体动作和对话。
腔调句式 = [
    (r"嘴角[^，。]{0,6}弧度", "嘴角弧度式"),
    (r"心中暗道", "心中暗道"),
    (r"大事不妙", "大事不妙"),
    (r"眼神[^，。]{0,4}一冷", "眼神一冷式"),
    (r"空气[^，。]{0,4}凝固", "空气凝固式"),
    (r"不由得[^，。]{0,8}", "不由得式"),
    (r"仿佛[^，。]{0,12}一般", "仿佛…一般"),
    (r"一股[^，。]{0,8}涌上心头", "涌上心头式"),
    (r"深吸一口气", "深吸一口气"),
    (r"瞳孔[^，。]{0,4}(骤缩|一缩|地震)", "瞳孔式"),
    (r"冷冷地(说道|开口|一笑)", "冷冷地式"),
    (r"嘴角勾起", "嘴角勾起"),
    (r"此时的[他她]还不知道", "明示预告式假伏笔"),
    (r"[他她]还不知道的是", "全知预告式"),
    (r"殊不知", "殊不知全知式"),
]

# 认这些分场/分章标题：
# - “## 第 1 场｜标题”“### 第三章 标题”“## 任意小标题”（一级标题 # 书名 不算分场）
# - 无 # 的“第 1 场”“第一场｜茶楼”“第三章 标题”
# - 中文序号标点形式“（一）”“(三)”“一、”（不认孤立阿拉伯数字，避免正文里的验证码/倒计时误判）
章节标题 = re.compile(
    r"^\s*(?:#*\s*第\s*[一二三四五六七八九十百零\d]+\s*[场章回节](?:[\s｜|:：、.．\-—][^。]{0,40})?"
    r"|#{2,}\s*\S.{0,40}"
    r"|[（(][一二三四五六七八九十百零\d]+[）)]"
    r"|[一二三四五六七八九十百]+[、.．])\s*$"
)
# “# 第一章 标题”这种用一级标题分章的稿子也要认；别的一级标题当书名，不算分场
一级标题分场 = re.compile(r"^\s*#\s*第\s*[一二三四五六七八九十百零\d]+\s*[场章回节]")
个位 = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
汉字 = re.compile(r"[一-鿿]")
引号台词 = re.compile(r"“[^”\n]*”|「[^」\n]*」|『[^』\n]*』|\"[^\"\n]*\"")


def 读文本(路径) -> str:
    """先按 UTF-8 读，不行再按 GB18030 读（记事本、WPS 另存出来的稿子常是这个编码）。"""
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


def 数含标点(s: str) -> int:
    return len(re.sub(r"\s", "", s))


def 中文数(s: str):
    """一到九十九；认不出返回 None。"""
    if "十" not in s:
        return 个位.get(s)
    前, _, 后 = s.partition("十")
    十位 = 个位.get(前) if 前 else 1
    零头 = 个位.get(后) if 后 else 0
    return None if 十位 is None or 零头 is None else 十位 * 10 + 零头


def 数字标题行(行):
    """独占一行的光数字（1 2 3 或 一 二 三），只有全文没有别的分场标题、
    并且从 1 起连着排（至少 3 个）时才算标题；正文里“三、二、一”的倒计时不会被当成分场。"""
    if any(章节标题.match(l) for l in 行):
        return set()
    阿拉伯 = [(i, int(l.strip())) for i, l in enumerate(行) if re.fullmatch(r"\s*\d{1,3}\s*", l)]
    中文 = [(i, 中文数(l.strip())) for i, l in enumerate(行) if re.fullmatch(r"\s*[一二三四五六七八九十]{1,3}\s*", l)]
    for 候 in (阿拉伯, 中文):
        if len(候) >= 3 and [n for _, n in 候] == list(range(1, len(候) + 1)):
            return {i for i, _ in 候}
    return set()


def 分章(行):
    数字行 = 数字标题行(行)
    章 = []
    标题, 内容 = "（场前内容）", []
    for i, l in enumerate(行):
        if re.match(r"^\s*#\s+", l) and not 一级标题分场.match(l):
            continue
        if 章节标题.match(l) or i in 数字行:
            if 内容 or 章:
                章.append((标题, 内容))
            标题, 内容 = l.strip().lstrip("#").strip(), []
        else:
            内容.append(l)
    章.append((标题, 内容))
    return [(t, c) for t, c in 章 if 数汉字("\n".join(c)) > 0]


def 照抄检查(正文: str, 大纲: str, 窗口: int = 12):
    """找大纲里连续 窗口 个汉字原样出现在正文里的片段。"""
    正 = "".join(汉字.findall(正文))
    纲 = "".join(汉字.findall(大纲))
    正文片段 = {正[i:i + 窗口] for i in range(len(正) - 窗口 + 1)}
    命中, i = [], 0
    while i <= len(纲) - 窗口:
        if 纲[i:i + 窗口] in 正文片段:
            j = i + 窗口
            while j < len(纲) and 纲[i:j + 1] in 正:
                j += 1
            命中.append(纲[i:j])
            i = j
        else:
            i += 1
    return 命中


def 重复短语(段落, 最短: int = 4, 最长: int = 8, 至少: int = 4):
    """找反复出现的说法。不靠词表，哪个模型写的都能扫出它自己的口头禅。

    只在一个小句里面取片段，不跨标点。短的片段如果包在一个更长的片段里、
    次数又不比它多，算同一处，只报长的。
    """
    计数 = Counter()
    for 小句 in re.split(r"[^一-鿿]+", "\n".join(段落)):
        for n in range(最短, 最长 + 1):
            for i in range(len(小句) - n + 1):
                计数[小句[i:i + n]] += 1
    候选 = sorted(((w, c) for w, c in 计数.items() if c >= 至少),
                key=lambda x: (-len(x[0]), -x[1]))
    留 = []
    for w, c in 候选:
        if not any(w in k and c <= kc for k, kc in 留):
            留.append((w, c))
    return sorted(留, key=lambda x: (-x[1], -len(x[0])))


def 找套话表(正文路径: str):
    """在正文所在的文件夹和往上两层里找 套话表.md。"""
    夹 = Path(正文路径).resolve().parent
    for _ in range(3):
        表 = 夹 / "套话表.md"
        if 表.is_file():
            return 表
        if 夹.parent == 夹:
            break
        夹 = 夹.parent
    return None


def 读套话表(路径) -> list:
    条目 = []
    for l in 读文本(路径).splitlines():
        l = l.strip()
        if not l or l.startswith(("#", ">")):
            continue
        l = re.sub(r"^(?:[-*•]|\d+[.、．)）])\s*", "", l)
        l = l.strip(" \t“”\"'‘’「」『』")
        if len(l) >= 2 and l not in 条目:
            条目.append(l)
    return 条目


def 套话次数(条: str, 文本: str) -> int:
    """条目里的“……”或“...”当成中间隔着不超过 20 个字、不跨句。"""
    if "……" in 条 or "..." in 条:
        段 = [re.escape(x) for x in re.split(r"……|\.\.\.", 条) if x]
        if not 段:
            return 0
        return len(re.findall(r"[^。！？\n]{0,20}".join(段), 文本))
    return 文本.count(条)


def 统计词表(文本: str, 词表: list[str]) -> list[tuple[str, int]]:
    计数 = {w: 文本.count(w) for w in 词表}
    return [(w, c) for w, c in sorted(计数.items(), key=lambda x: -x[1]) if c]


def main(正文路径: str, 大纲路径: str | None, 套话表路径: str | None = None) -> None:
    文本 = 读文本(正文路径)
    行 = 文本.splitlines()
    段落 = [l.strip() for l in 行 if l.strip() and not 章节标题.match(l) and not re.match(r"^#\s+", l)]
    总字 = 数汉字(文本)
    含标点 = 数含标点(文本)
    千 = max(总字, 1) / 1000

    def 每千(n):
        return f"{n}（每千汉字 {n / 千:.1f}）"

    感叹 = 文本.count("！") + 文本.count("!")
    破折 = 文本.count("——")
    不是而是 = len(re.findall(r"不是[^。！？\n]{0,20}而是", 文本))
    比喻 = sum(文本.count(w) for w in 比喻词)
    加粗 = len(re.findall(r"\*\*[^*\n]+\*\*", 文本))

    台词片段 = 引号台词.findall("\n".join(段落))
    叙述段 = [p for p in 段落 if not 引号台词.search(p)]
    对话字 = sum(数汉字(q) for q in 台词片段)
    对话占比 = 对话字 / max(总字, 1)

    print(f"总汉字：{总字}（含标点、去空白共 {含标点} 字，平台后台字数通常接近后者）")
    print(f"对话汉字占比：{对话占比:.0%}" + ("  ← 偏低，检查是不是写成梗概或大段心理/说明过多" if 总字 >= 1000 and 对话占比 < 0.12 else ""))
    print(f"感叹号：{每千(感叹)}")
    print(f"破折号：{每千(破折)}")
    print(f"“不是……而是”：{不是而是}")
    print(f"比喻词（{'/'.join(比喻词)}）：{每千(比喻)}")
    print(f"加粗：{加粗}")
    print()

    章 = 分章(行)
    print(f"共 {len(章)} 场（每场：含标点字 / 汉字 / 感叹号 / 破折号 / 情绪+动作套话）")
    for 标题, 内容 in 章:
        s = "\n".join(内容)
        词 = sum(s.count(w) for w in 情绪词) + sum(s.count(w) for w in 动作套话)
        print(f"  {标题[:24]}：{数含标点(s)} / {数汉字(s)} / {s.count('！') + s.count('!')} / {s.count('——')} / {词}")
    print()

    情绪出现 = 统计词表(文本, 情绪词)
    print("情绪词：" + ("、".join(f"{w}×{c}" for w, c in 情绪出现) if 情绪出现 else "没有"))

    动作出现 = 统计词表(文本, 动作套话)
    print("高频动作套话：" + ("、".join(f"{w}×{c}" for w, c in 动作出现) if 动作出现 else "没有"))
    print()

    腔调命中 = []
    for 模式, 名 in 腔调句式:
        c = len(re.findall(模式, 文本))
        if c:
            腔调命中.append((名, c))
    腔调总 = sum(c for _, c in 腔调命中)
    print(f"AI 腔调句式（句式级，密度每千汉字 {腔调总 / 千:.1f}）：" +
          ("、".join(f"{n}×{c}" for n, c in sorted(腔调命中, key=lambda x: -x[1])) if 腔调命中 else "没有") +
          ("  ← 密度偏高，逐处改成具体动作和对话" if 腔调总 / 千 > 2 else ""))
    print()

    # 门槛跟着篇幅走：大约每 4500 个汉字出现一次以上才报，最少 4 次，免得长稿子列出一大堆
    至少 = max(4, round(总字 / 4500))
    短语 = 重复短语(段落, 至少=至少)
    print(f"重复短语（4 到 8 个字，出现 {至少} 次以上，最多列 40 条。人名、地名、物件带出来的不算，"
          "看动作、神态、过渡的说法有没有写成口头禅）：")
    if 短语:
        条 = [f"{w}×{c}" for w, c in 短语[:40]]
        for i in range(0, len(条), 8):
            print("  " + "、".join(条[i:i + 8]))
    else:
        print("  没有")
    print()

    # 后半篇有没有碎成一行一句：总字 ≥ 4000 才比较前后半篇短段比例，避免单场试水误报
    if 总字 >= 4000 and len(叙述段) >= 10:
        半 = len(叙述段) // 2
        def 短段比例(ps):
            return sum(1 for p in ps if 0 < 数汉字(p) <= 10) / max(len(ps), 1)
        前, 后 = 短段比例(叙述段[:半]), 短段比例(叙述段[半:])
        print(f"叙述短段（≤10 字）比例：前半篇 {前:.0%}，后半篇 {后:.0%}"
              + ("  ← 后半篇明显更碎，看看是不是写长了退化" if 后 - 前 > 0.08 else ""))
    else:
        print("叙述短段前后半篇对比：篇幅尚短（<4000 汉字），暂跳过。")
    print()

    print("各场最后一段（看是不是都一个收法，或混进了总结感慨）：")
    for 标题, 内容 in 章:
        末 = [l.strip() for l in 内容 if 数汉字(l) > 0]
        if 末:
            print(f"  {标题[:16]}：{末[-1][:42]}")
    print()

    长段 = sorted(段落, key=数汉字, reverse=True)[:5]
    print("最长的 5 段（汉字数：开头，超 150 字注意手机阅读压力和漫剧可画性）：")
    for p in 长段:
        print(f"  {数汉字(p)}：{p[:32]}…")

    # 平台排版体检（迭代第2轮·抖音卡12）：知乎盐选手机阅读口径，只报 WARN 级信号
    省略 = 文本.count("……") + 文本.count("...")
    连短对, 最长连短对 = 0, 0
    for p in 段落:
        if 引号台词.search(p) and 数汉字(p) <= 30:
            连短对 += 1
            最长连短对 = max(最长连短对, 连短对)
        else:
            连短对 = 0
    段长中位 = sorted(数汉字(p) for p in 段落)[len(段落) // 2] if 段落 else 0
    print(f"\n平台排版体检：段长中位数 {段长中位} 汉字；省略号 {每千(省略)}；最长连续短对话 {最长连短对} 段"
          + ("  ← 连续短对话堆砌，插动作/叙述段打断" if 最长连短对 >= 6 else "")
          + ("；省略号偏密，删冗余停顿" if 省略 / 千 > 3 else ""))

    for 标记 in 作者备注标记:
        if 标记 in 文本:
            print(f"\n注意：正文里出现了“{标记}”，检查是不是混进了作者备注或流程文字。")

    if 大纲路径:
        命中 = 照抄检查(文本, 读文本(大纲路径))
        print(f"\n照抄大纲（连续 12 字以上相同）：{len(命中)} 处")
        for h in 命中[:10]:
            print(f"  {h}")

    表 = Path(套话表路径) if 套话表路径 else 找套话表(正文路径)
    if 表 is None:
        print("\n套话表：没找到 套话表.md，跳过。")
    elif not 表.is_file():
        print(f"\n套话表：找不到 {表}，跳过。")
    else:
        条目 = 读套话表(表)
        中 = [(t, 套话次数(t, 文本)) for t in 条目]
        中 = [(t, c) for t, c in 中 if c]
        print(f"\n套话表（{表}，共 {len(条目)} 条）："
              + ("、".join(f"{t}×{c}" for t, c in 中) if 中 else "一条没中"))


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")
    参数 = argparse.ArgumentParser(description="短篇正文统计，用来找可疑的地方，不是及格线。")
    参数.add_argument("正文", help="正文.md")
    参数.add_argument("大纲", nargs="?", help="大纲.md，给了就查正文有没有照抄大纲原话")
    参数.add_argument("--套话表", help="套话表.md；不写就在正文所在的文件夹和往上两层里找")
    a = 参数.parse_args()
    main(a.正文, a.大纲, a.套话表)
