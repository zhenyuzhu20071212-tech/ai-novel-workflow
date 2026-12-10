#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""qc_check.py v2 —— AI 小说校订校验器（对抗性重写版）

能力
  1. 禁词扫描：Aho-Corasick 单次遍历，最长匹配优先，重叠不重复计数，
     报告行号/列号，另检出「被标点拆开」的变体（如「嘴角，勾起」）。
  2. 汉字计数：覆盖基本区 / 扩展 A / 兼容区 / 扩展 B-H / 〇。
  3. 中文数字金额提取：阿拉伯 / 全角 / 中文小写 / 正式大写，含 元·万·亿 上下文。
  4. 段落长度统计：段落数、每段汉字数、均值 / 中位数 / 最大值、过长段落告警。
  5. 前 300 汉字钩子检查占位：可扩展规则骨架 + 占位判定（见 evaluate_hook_rule）。
  6. 账本等式校验：ast 安全求值 + Decimal；支持全角、括号、×÷、千分位、
     小数、负数、中文数字、等号后跨行；严禁调用 eval / exec 内置函数。
  7. 文件头剥离：仅识别「行首 ---」的 front matter，仅识别标题形式的「校订记录」。
  8. JSON 报告模式：--json，stdout 为纯 JSON（人类可读输出全部关闭）。

CLI（向后兼容）
  python3 qc_check.py 正文.md [--ledger 账本.md] [--json] [--max-para N] [--no-variant]

退出码
  0 = 通过（无 blocking 问题）
  1 = 发现问题（禁词命中 / 等式不成立或无法解析 / 空文件或零汉字）
  2 = 用法或 IO 错误（参数错误、文件不存在、编码错误）

仅依赖 Python 标准库。
"""

from __future__ import annotations

import argparse
import ast
import bisect
import json
import re
import statistics
import sys
import unicodedata
from collections import deque
from decimal import Decimal, DivisionByZero, InvalidOperation, ROUND_HALF_UP, getcontext
from pathlib import Path

getcontext().prec = 40

VERSION = "2.0"

# ---------------------------------------------------------------------------
# 常量
# ---------------------------------------------------------------------------

# 与 v1 保持同一词表（向后兼容）；v2 内部按长度降序自动做最长匹配。
BANNED = [
    "不禁", "仿佛", "嘴角勾起", "心中一紧", "深吸一口气", "空气凝固", "时间静止",
    "嘴角勾起一抹", "不由得", "心头一震", "瞳孔骤缩", "浑身一震",
]

# 全角/异体符号 -> ASCII。全部为 1:1 映射，保证 translate 后下标仍可回指原文。
FULLWIDTH_MAP = str.maketrans({
    "０": "0", "１": "1", "２": "2", "３": "3", "４": "4",
    "５": "5", "６": "6", "７": "7", "８": "8", "９": "9",
    "＋": "+", "－": "-", "−": "-", "＊": "*", "×": "*", "✖": "*",
    "／": "/", "÷": "/", "＝": "=", "（": "(", "）": ")",
    "，": ",", "．": ".", "　": " ",
})

# 汉字：〇 + 扩展 A + 基本区 + 兼容表意文字 + 扩展 B-H（含 U+30000 起）
RE_HANZI_ALL = re.compile(
    "[\u3007\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff"
    "\U00020000-\U000323af\U00030000-\U0003134f]"
)
RE_HANZI_BASIC = re.compile(r"[\u4e00-\u9fff]")
RE_HANZI_EXTA = re.compile(r"[\u3400-\u4dbf]")
RE_HANZI_COMPAT = re.compile(r"[\uf900-\ufaff]")
RE_HANZI_EXTB = re.compile("[\U00020000-\U000323af\U00030000-\U0003134f]")

# 中文数字
CN_DIGITS = {
    "零": 0, "〇": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4,
    "五": 5, "六": 6, "七": 7, "八": 8, "九": 9,
    "壹": 1, "贰": 2, "叁": 3, "肆": 4, "伍": 5,
    "陆": 6, "柒": 7, "捌": 8, "玖": 9,
    "0": 0, "1": 1, "2": 2, "3": 3, "4": 4,
    "5": 5, "6": 6, "7": 7, "8": 8, "9": 9,
    "０": 0, "１": 1, "２": 2, "３": 3, "４": 4,
    "５": 5, "６": 6, "７": 7, "８": 8, "９": 9,
}
CN_SMALL_UNITS = {"十": 10, "拾": 10, "百": 100, "佰": 100, "千": 1000, "仟": 1000}
CN_BIG_UNITS = {"万": 10000, "萬": 10000, "亿": 100000000, "億": 100000000}
CN_SUFFIX = set("元圆块整正")
CN_ZERO = set("零〇")
CN_TOKEN_CHARS = (
    set(CN_DIGITS) | set(CN_SMALL_UNITS) | set(CN_BIG_UNITS)
    | CN_SUFFIX | CN_ZERO | set(",.")
)
CN_CHAR_CLASS = "".join(sorted(c for c in CN_TOKEN_CHARS if len(c) == 1))
# 数字 token：阿拉伯/全角/中文数字/单位/千分位/小数点 的连续串
NUM_TOKEN_RE = re.compile(r"[" + re.escape(CN_CHAR_CLASS) + r"]+(?:\.[" + re.escape(CN_CHAR_CLASS) + r"]+)?")
RE_ASCII_DIGITS = re.compile(r"[0-9０-９]+")

# 等式候选（在 FULLWIDTH_MAP 归一化后的文本上匹配）
EQ_CHAR_CLASS = (
    "0-9,.\\+\\-*/()"
    "零〇一二三四五六七八九十百千万亿两壹贰叁肆伍陆柒捌玖拾佰仟萬億元圆块 \t"
)
EQ_RE = re.compile(
    r"(?<![0-9A-Za-z])([" + EQ_CHAR_CLASS + r"]+)"
    r"=([ \t]*\n?[ \t]*[" + EQ_CHAR_CLASS + r"]+)"
)
RE_EQ_MARK = re.compile(r"=")
RE_CHAIN_TAIL = re.compile(r"[ \t]*=")

MONEY_CONTEXT = (
    "金额", "共计", "合计", "总计", "支付", "收到", "转账", "存款", "余额",
    "工资", "红包", "彩礼", "赔", "赚", "欠款", "报价", "售价", "收入", "支出",
    "借", "还", "罚", "奖金", "房款", "首付", "元", "块", "钱", "¥", "￥",
)
MONEY_SUFFIX_RE = re.compile(r"[元圆块整正]$")
AMOUNT_RE = re.compile(
    r"(?<![0-9A-Za-z])(?:[¥￥]\s*)?("
    r"[0-9０-９][0-9０-９,]*(?:\.[0-9０-９]+)?[万亿元圆块]?"
    r"|[零〇一二三四五六七八九十百千万亿两壹贰叁肆伍陆柒捌玖拾佰仟萬億]+[元圆块]?"
    r")"
)
NON_MONEY_TAIL = set("点时分岁年月日章节个次条第件岁名位")

# 钩子规则骨架：后续把真实检查函数注册进 HOOK_CHECKERS 即可去占位。
HOOK_CHECKERS = {}
HOOK_RULE_SPECS = [
    {
        "name": "conflict_in_first_100",
        "how_to": "实现 def checker(text)->bool：判断前 100 汉字是否抛出核心冲突/异常事件；"
                  "可用规则引擎或 LLM 打分，注册进 HOOK_CHECKERS['conflict_in_first_100']。",
    },
    {
        "name": "hook_at_300",
        "how_to": "实现 def checker(text)->bool：判断第 300 汉字处是否留下未闭合悬念；"
                  "注册进 HOOK_CHECKERS['hook_at_300']。",
    },
    {
        "name": "no_scenery_opening",
        "how_to": "实现 def checker(text)->bool：判断开篇是否以环境/外貌描写开头（应为 False）；"
                  "注册进 HOOK_CHECKERS['no_scenery_opening']。",
    },
    {
        "name": "first_person_voice",
        "how_to": "实现 def checker(text)->bool：判断是否第一人称、口语化短句；"
                  "注册进 HOOK_CHECKERS['first_person_voice']。",
    },
]


class QCError(Exception):
    """可预期的校验错误（不打印 traceback）。"""


# ---------------------------------------------------------------------------
# Aho-Corasick 自动机（标准库实现，单次 O(n) 遍历，避免 O(n·m) 逐词 count）
# ---------------------------------------------------------------------------

class AhoCorasick:
    def __init__(self, words):
        self.goto = [{}]
        self.fail = [0]
        self.out = [[]]  # 每个节点输出 (长度, 词)，构建后按长度降序
        for w in words:
            if not w:
                continue
            node = 0
            for ch in w:
                if ch not in self.goto[node]:
                    self.goto[node][ch] = len(self.goto)
                    self.goto.append({})
                    self.fail.append(0)
                    self.out.append([])
                node = self.goto[node][ch]
            self.out[node].append((len(w), w))
        self._build_fail()

    def _build_fail(self):
        q = deque()
        for ch, nxt in self.goto[0].items():
            self.fail[nxt] = 0
            q.append(nxt)
        while q:
            cur = q.popleft()
            # 继承 fail 链上的输出
            f = self.fail[cur]
            for length, word in self.out[f]:
                self.out[cur].append((length, word))
            self.out[cur].sort(key=lambda x: -x[0])
            for ch, nxt in self.goto[cur].items():
                q.append(nxt)
                state = self.fail[cur]
                while state and ch not in self.goto[state]:
                    state = self.fail[state]
                self.fail[nxt] = self.goto[state].get(ch, 0) if state or ch in self.goto[state] else 0
                if self.fail[nxt] == nxt:
                    self.fail[nxt] = 0

    def iter_matches(self, text):
        """产出 (start, end, word, overlaps)，最长匹配优先。

        不能在短词终点就立刻输出（「嘴角勾起」会比「嘴角勾起一抹」先到达），
        因此先收集全部候选，再按起点分组取 end 最大者；扫描仍是一次 O(n)。
        """
        state = 0
        candidates = []
        for i, ch in enumerate(text):
            while state and ch not in self.goto[state]:
                state = self.fail[state]
            state = self.goto[state].get(ch, 0)
            for length, word in self.out[state]:
                candidates.append((i - length + 1, i + 1, word))

        best = {}
        for start, end, word in candidates:
            cur = best.get(start)
            if cur is None or end > cur[0]:
                best[start] = (end, word)
        for start in sorted(best):
            end, word = best[start]
            overlaps = sorted({w for s, e, w in candidates if s == start and w != word})
            yield start, end, word, overlaps


# ---------------------------------------------------------------------------
# 位置 / IO 工具
# ---------------------------------------------------------------------------

def make_line_index(text):
    starts = [0]
    for i, ch in enumerate(text):
        if ch == "\n":
            starts.append(i + 1)
    return starts


def offset_to_linecol(starts, offset):
    idx = bisect.bisect_right(starts, offset) - 1
    return idx + 1, offset - starts[idx] + 1


def read_text(path):
    try:
        return Path(path).read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as exc:
        raise QCError(f"无法读取文件 {path}: {exc}")


def emit(msg, as_json=False, file=None):
    if not as_json:
        print(msg, file=file or sys.stdout)


def emit_error(msg, as_json):
    if as_json:
        print(json.dumps(
            {"version": VERSION, "status": "error", "exit_code": 2, "error": msg},
            ensure_ascii=False,
        ))
    else:
        print("错误: " + msg, file=sys.stderr)
    return 2


# ---------------------------------------------------------------------------
# 文件头剥离：只认行首 --- 的 front matter 与标题形式的「校订记录」
# ---------------------------------------------------------------------------

RE_FM_OPEN = re.compile(r"^\ufeff?\s*---\s*$")
RE_FM_CLOSE = re.compile(r"^\s*(?:---|\.\.\.)\s*$")
RE_REVISION_HEADING = re.compile(r"^\s*(?:#{1,6}\s*)?校订记录\s*[:：]?\s*$")


def strip_header(raw):
    """返回 (body, body_offset, meta)。body_offset 用于把命中位置回指原文行号。"""
    lines = raw.splitlines(keepends=True)
    meta = {
        "front_matter_stripped": False,
        "front_matter_lines": None,
        "revision_heading_line": None,
        "truncated": False,
        "notes": [],
    }
    start_line = 0
    if lines and RE_FM_OPEN.match(lines[0].rstrip("\r\n")):
        end = None
        for j in range(1, len(lines)):
            if RE_FM_CLOSE.match(lines[j].rstrip("\r\n")):
                end = j
                break
        if end is not None:
            # 不受 2000 字窗口限制，按行找结束分隔线
            start_line = end + 1
            meta["front_matter_stripped"] = True
            meta["front_matter_lines"] = [1, end + 1]
        else:
            meta["notes"].append("首行为 --- 但未找到行首结束分隔线，未剥离（避免误伤正文）")
    elif lines and lines[0].lstrip().startswith("#"):
        # 工作台文件惯例：# 标题 + 元数据条目 + --- 分隔线，之后才是正文（小落 2026-12-10 补）
        for j in range(1, min(len(lines), 41)):
            if RE_FM_CLOSE.match(lines[j].rstrip("\r\n")):
                start_line = j + 1
                meta["front_matter_stripped"] = True
                meta["front_matter_lines"] = [1, j + 1]
                meta["notes"].append("已按「# 标题块 + --- 分隔线」惯例剥离文件头")
                break

    cut = None
    for j in range(start_line, len(lines)):
        if RE_REVISION_HEADING.match(lines[j].rstrip("\r\n")):
            cut = j
            break
    if cut is not None:
        meta["revision_heading_line"] = cut + 1
        meta["truncated"] = True
    end_line = cut if cut is not None else len(lines)
    body = "".join(lines[start_line:end_line])
    body_offset = sum(len(x) for x in lines[:start_line])
    return body, body_offset, meta


# ---------------------------------------------------------------------------
# 禁词扫描
# ---------------------------------------------------------------------------

def _is_punct_or_space(ch):
    cat = unicodedata.category(ch)
    return cat.startswith("P") or cat.startswith("Z") or ch in "\r\n\t"


def build_normalized_view(text):
    """删除标点/空白用于「禁词被标点拆开」检测，同时保留原下标映射。"""
    chars, idx_map = [], []
    for i, ch in enumerate(text):
        if _is_punct_or_space(ch):
            continue
        chars.append(ch)
        idx_map.append(i)
    return "".join(chars), idx_map


def scan_banned(body, body_offset, line_starts, allow_variant=True):
    ac = AhoCorasick(BANNED)
    exact = []
    last_end = -1
    for start, end, word, overlaps in ac.iter_matches(body):
        if start < last_end:
            # 与更长的命中重叠 -> 不重复计数（最长匹配优先）
            continue
        line, col = offset_to_linecol(line_starts, body_offset + start)
        exact.append({
            "word": word, "line": line, "col": col,
            "start": body_offset + start, "end": body_offset + end,
            "length": len(word), "variant": False,
            "overlaps": overlaps,
        })
        last_end = end

    variants = []
    if allow_variant:
        norm, idx_map = build_normalized_view(body)
        ac2 = AhoCorasick(BANNED)
        exact_spans = [(h["start"] - body_offset, h["end"] - body_offset) for h in exact]
        v_last_end = -1
        for start, end, word, overlaps in ac2.iter_matches(norm):
            if start < v_last_end:
                continue
            o_start, o_end = idx_map[start], idx_map[end - 1] + 1
            if o_end - o_start == len(word):
                continue  # 没有插入标点，属于精确命中
            if o_end - o_start > len(word) + 4:
                continue  # 跨度过长（跨句/空行粘连），避免把无关文字拼成禁词
            if any(a <= o_start and o_end <= b for a, b in exact_spans):
                continue  # 已被精确命中覆盖
            line, col = offset_to_linecol(line_starts, body_offset + o_start)
            variants.append({
                "word": word, "line": line, "col": col,
                "start": body_offset + o_start, "end": body_offset + o_end,
                "length": len(word), "variant": True,
                "overlaps": overlaps,
                "note": "禁词被标点/空白拆开，疑似绕过，建议人工复核",
            })
            v_last_end = end

    hits = exact + variants
    return {
        "count": len(hits),
        "exact_count": len(exact),
        "variant_count": len(variants),
        "longest_match_first": True,
        "hits": hits,
    }


# ---------------------------------------------------------------------------
# 汉字计数（一次遍历，分类统计，不构造大列表）
# ---------------------------------------------------------------------------

def count_hanzi(body):
    total = basic = ext_a = compat = ext_b = other = 0
    for m in RE_HANZI_ALL.finditer(body):
        total += 1
        ch = m.group(0)
        if RE_HANZI_BASIC.fullmatch(ch):
            basic += 1
        elif RE_HANZI_EXTA.fullmatch(ch):
            ext_a += 1
        elif RE_HANZI_COMPAT.fullmatch(ch):
            compat += 1
        elif RE_HANZI_EXTB.fullmatch(ch):
            ext_b += 1
        else:
            other += 1
    return {
        "total": total, "basic": basic, "ext_a": ext_a,
        "compat": compat, "ext_b_plus": ext_b, "other_including_ling": other,
    }


# ---------------------------------------------------------------------------
# 中文数字 / 金额
# ---------------------------------------------------------------------------

def cn_to_decimal(s):
    """把中文数字金额串换算为 Decimal。

    支持：一千二百 / 两万三千五百 / 壹万贰仟 / 十二万零三百 / 一千二百元 /
          1万2千 / 12万 / 三千五（口语，无「零」时按省略单位推断）。
    不支持：口语连写含「零」的歧义串（按字面解析，显式写全即可）。
    """
    raw = s.strip().translate(FULLWIDTH_MAP)  # 全角数字/逗号先归一
    raw = raw.replace(",", "")  # 千分位不参与中文数字逐级解析
    raw = raw.lstrip("¥￥").strip()
    raw = re.sub(r"[元圆块整正]+$", "", raw)
    if not raw:
        raise ValueError("空金额串")

    has_zero = any(ch in CN_ZERO for ch in raw)
    tokens = []
    i, n = 0, len(raw)
    while i < n:
        m = RE_ASCII_DIGITS.match(raw, i)
        if m:
            tokens.append(("num", int(m.group(0).translate(FULLWIDTH_MAP))))
            i = m.end()
            continue
        ch = raw[i]
        if ch in CN_DIGITS:
            tokens.append(("num", CN_DIGITS[ch]))
        elif ch in CN_SMALL_UNITS:
            tokens.append(("small", CN_SMALL_UNITS[ch]))
        elif ch in CN_BIG_UNITS:
            tokens.append(("big", CN_BIG_UNITS[ch]))
        elif ch in CN_ZERO or ch in CN_SUFFIX or ch == ",":
            pass
        else:
            raise ValueError(f"非法中文数字字符「{ch}」")
        i += 1

    if not tokens:
        raise ValueError("无可解析数字")

    result = Decimal(0)
    section = Decimal(0)
    num = 0
    last_unit = 0
    for kind, value in tokens:
        if kind == "num":
            num = value
        elif kind == "small":
            if num == 0:
                num = 1  # 「十五」「十五万」
            section += Decimal(num) * value
            num = 0
            last_unit = value
        else:  # big
            section += Decimal(num)
            num = 0
            if section == 0:
                section = Decimal(1)
            result += section * value
            section = Decimal(0)
            last_unit = 0

    if num and last_unit >= 100 and not has_zero:
        # 口语「三千五」= 3500、「一千二」= 1200
        tail = Decimal(num) * (last_unit // 10)
    else:
        tail = Decimal(num)
    return result + section + tail


def number_token_to_decimal(tok):
    """数字 token -> Decimal。先处理阿拉伯/全角 + 千分位，再退化到中文数字。"""
    raw = tok.translate(FULLWIDTH_MAP).strip()
    core = re.sub(r"[元圆块整正]+$", "", raw)
    if "," in core:
        if not re.fullmatch(r"[0-9]{1,3}(?:,[0-9]{3})+(?:\.[0-9]+)?", core):
            raise ValueError(f"千分位格式非法: {tok}")
        core = core.replace(",", "")
    if re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", core):
        return Decimal(core)
    return cn_to_decimal(tok)


def extract_amounts(body, body_offset, line_starts):
    """提取正文金额（阿拉伯/全角/中文/大写），换算数值并标注上下文。"""
    items = []
    skipped_plain = 0
    for m in AMOUNT_RE.finditer(body):
        raw = m.group(1)
        tail = body[m.end():m.end() + 1]
        ctx = body[max(0, m.start() - 12):m.end() + 4]
        has_suffix = bool(MONEY_SUFFIX_RE.search(raw)) or raw[-1:] in "万亿萬億"
        has_context = any(k in ctx for k in MONEY_CONTEXT)
        is_cn = bool(re.search(r"[零〇一二三四五六七八九十百千万亿两壹贰叁肆伍陆柒捌玖拾佰仟萬億]", raw))
        if tail in NON_MONEY_TAIL and not has_suffix:
            is_amount = False
        else:
            is_amount = has_suffix or has_context or is_cn
        try:
            value = number_token_to_decimal(raw)
            value_str = str(value)
        except (ValueError, InvalidOperation) as exc:
            value_str = None
            is_amount = False
        if not is_amount:
            skipped_plain += 1
            # 仍记录换算结果，满足「都能提取并换算」，但标为非金额数字
        line, col = offset_to_linecol(line_starts, body_offset + m.start(1))
        items.append({
            "raw": raw, "value": value_str, "line": line, "col": col,
            "is_amount": is_amount,
            "kind": "cn" if is_cn else ("fullwidth" if re.search(r"[０-９]", raw) else "arabic"),
        })
    return {"count": len(items), "amount_count": sum(1 for x in items if x["is_amount"]),
            "non_amount_number_count": skipped_plain, "items": items}


# ---------------------------------------------------------------------------
# 段落统计 / 钩子占位 / 时段提示
# ---------------------------------------------------------------------------

def paragraph_stats(body, max_para):
    blocks = re.split(r"\n\s*\n", body)
    counts = []
    for block in blocks:
        if not block.strip():
            continue
        c = sum(1 for _ in RE_HANZI_ALL.finditer(block))
        counts.append(c)
    if counts:
        mean = round(statistics.mean(counts), 2)
        median = round(float(statistics.median(counts)), 2)
        maximum = max(counts)
    else:
        mean = median = maximum = 0
    overlong = [
        {"paragraph_index": i + 1, "hanzi": c, "threshold": max_para}
        for i, c in enumerate(counts) if c > max_para
    ]
    return {
        "count": len(counts), "hanzi_per_paragraph": counts,
        "mean": mean, "median": median, "max": maximum,
        "max_para_threshold": max_para, "overlong": overlong,
    }


def evaluate_hook_rule(spec, first_300_hanzi, real_checker=None):
    """钩子规则骨架。

    后续接入真实钩子规则的方式：
      1. 实现 def checker(text: str) -> bool（规则引擎或 LLM 打分均可）；
      2. 注册进 HOOK_CHECKERS[spec['name']]，或作为 real_checker 传入；
      3. 本函数即返回 {"result": bool, "placeholder": False}。
    未注册时恒返回 result=None 的占位结果，不参与阻断判定。
    """
    if real_checker is None:
        real_checker = HOOK_CHECKERS.get(spec["name"])
    if real_checker is None:
        return {"name": spec["name"], "result": None, "placeholder": True,
                "how_to": spec["how_to"]}
    try:
        return {"name": spec["name"], "result": bool(real_checker(first_300_hanzi)),
                "placeholder": False, "how_to": spec["how_to"]}
    except Exception as exc:  # 真实规则异常不影响主流程
        return {"name": spec["name"], "result": None, "placeholder": True,
                "error": str(exc), "how_to": spec["how_to"]}


def hook_report(body):
    chars = []
    for m in RE_HANZI_ALL.finditer(body):
        chars.append(m.group(0))
        if len(chars) >= 300:
            break
    first_300 = "".join(chars)
    checks = [evaluate_hook_rule(spec, first_300) for spec in HOOK_RULE_SPECS]
    return {
        "first_300_hanzi": first_300,
        "hanzi_count": len(chars),
        "placeholder": True,
        "verdict": None,
        "checks": checks,
        "note": "占位模式：4 条规则均未接入真实实现，result 恒为 None，不阻断。"
                "接入方式见 evaluate_hook_rule 文档字符串与 HOOK_CHECKERS。",
    }


RE_PLAUSIBLE_TIME = re.compile(
    r"^[0-9０-９零〇一二三四五六七八九十两]{1,4}\s*[点时:：]?"
)


def time_warnings(body, body_offset, line_starts):
    out = []
    for m in re.finditer(r"凌晨", body):
        tail = body[m.end():m.end() + 8]
        plausible = bool(RE_PLAUSIBLE_TIME.match(tail))
        line, col = offset_to_linecol(line_starts, body_offset + m.start())
        out.append({
            "word": "凌晨", "line": line, "col": col,
            "context": tail.replace("\n", "\\n"),
            "verdict": "plausible" if plausible else "suspicious",
            "note": "后接具体时刻，视为合理语境" if plausible
                    else "未接具体时刻，需人工确认是否时段误用",
        })
    return {"total": len(out),
            "suspicious": sum(1 for x in out if x["verdict"] == "suspicious"),
            "items": out}


# ---------------------------------------------------------------------------
# 等式校验：ast 安全求值 + Decimal（无 eval / exec 调用）
# ---------------------------------------------------------------------------

class SafeCalcError(Exception):
    pass


def _node_value(node):
    if isinstance(node, ast.Expression):
        return _node_value(node.body)
    if isinstance(node, ast.Call):
        # 只允许 D("数字字符串")
        if (isinstance(node.func, ast.Name) and node.func.id == "D"
                and len(node.args) == 1 and not node.keywords
                and isinstance(node.args[0], ast.Constant)
                and isinstance(node.args[0].value, str)):
            return Decimal(node.args[0].value)
        raise SafeCalcError("非法调用")
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return Decimal(node.value)
    if isinstance(node, ast.UnaryOp):
        v = _node_value(node.operand)
        if isinstance(node.op, ast.USub):
            return -v
        if isinstance(node.op, ast.UAdd):
            return +v
        raise SafeCalcError("非法一元运算符")
    if isinstance(node, ast.BinOp):
        left, right = _node_value(node.left), _node_value(node.right)
        if isinstance(node.op, ast.Add):
            return left + right
        if isinstance(node.op, ast.Sub):
            return left - right
        if isinstance(node.op, ast.Mult):
            return left * right
        if isinstance(node.op, ast.Div):
            if right == 0:
                raise SafeCalcError("除零")
            return left / right
        raise SafeCalcError("非法二元运算符")
    raise SafeCalcError(f"非法 AST 节点: {type(node).__name__}")


def safe_calc(expr):
    """把受限表达式字符串解析为 AST 并白名单求值。注意：ast.parse 的
    mode='eval' 只是一个解析模式字符串，并非调用内置 eval()。"""
    try:
        tree = ast.parse(expr, mode="eval")
    except SyntaxError as exc:
        raise SafeCalcError(f"表达式语法错误: {exc}")
    return _node_value(tree)


def side_to_expr(side):
    """把等式一侧转成只含 D("...") 与 +-*/() 的受限表达式字符串。"""
    s = side.translate(FULLWIDTH_MAP)
    parts = []
    i, n = 0, len(s)
    while i < n:
        ch = s[i]
        if ch.isspace():
            i += 1
            continue
        m = NUM_TOKEN_RE.match(s, i)
        if m:
            tok = m.group(0)
            try:
                value = number_token_to_decimal(tok)
            except (ValueError, InvalidOperation) as exc:
                raise SafeCalcError(f"无法解析数字「{tok}」: {exc}")
            parts.append('D("' + str(value) + '")')
            i = m.end()
            continue
        if ch in "+-*/()":
            parts.append(ch)
            i += 1
            continue
        raise SafeCalcError(f"等式含非法字符「{ch}」")
    if not parts:
        raise SafeCalcError("等式一侧为空")
    return "".join(parts)


def verify_equation(lhs_raw, rhs_raw):
    """返回 (ok, lhs_value, rhs_value, note)。"""
    lhs_expr = side_to_expr(lhs_raw)
    rhs_expr = side_to_expr(rhs_raw)
    lhs_val = safe_calc(lhs_expr)
    rhs_val = safe_calc(rhs_expr)
    if lhs_val == rhs_val:
        return True, lhs_val, rhs_val, ""
    exponent = rhs_val.as_tuple().exponent
    q = -exponent if isinstance(exponent, int) and exponent < 0 else 0
    if q > 0:
        rounded = lhs_val.quantize(Decimal(1).scaleb(-q), rounding=ROUND_HALF_UP)
        if rounded == rhs_val:
            return True, lhs_val, rhs_val, f"按右侧 {q} 位小数四舍五入后相等"
    return False, lhs_val, rhs_val, ""


def check_ledger(text, path, line_starts):
    norm = text.translate(FULLWIDTH_MAP)  # 1:1 映射，下标可回指原文
    results = []
    covered = []
    for m in EQ_RE.finditer(norm):
        lhs_raw, rhs_raw = m.group(1), m.group(2)
        covered.append((m.start(), m.end()))
        line, col = offset_to_linecol(line_starts, m.start())
        item = {
            "raw": text[m.start():m.end()].replace("\n", "\\n"),
            "normalized": norm[m.start():m.end()].replace("\n", "\\n"),
            "line": line, "col": col,
            "lhs": lhs_raw.strip(), "rhs": rhs_raw.strip(),
            "ok": False, "lhs_value": None, "rhs_value": None,
            "note": "", "error": None,
        }
        tail = norm[m.end():m.end() + 8]
        if RE_CHAIN_TAIL.match(tail):
            item["error"] = "链式等式（等号后仍接等号），原脚本会静默截断，此处判为阻断"
            results.append(item)
            continue
        if not re.search(r"[0-9]", lhs_raw) or not re.search(r"[0-9]", rhs_raw):
            # 中文数字等式也合法，这里只拦截纯空白/无数字噪声
            if not re.search(r"[零〇一二三四五六七八九十百千万亿两壹贰叁肆伍陆柒捌玖拾佰仟萬億]", lhs_raw + rhs_raw):
                item["error"] = "等式一侧无有效数字"
                results.append(item)
                continue
        try:
            ok, lv, rv, note = verify_equation(lhs_raw, rhs_raw)
            item.update(ok=ok, lhs_value=str(lv), rhs_value=str(rv), note=note)
        except (SafeCalcError, InvalidOperation, DivisionByZero, ValueError) as exc:
            item["error"] = str(exc)
        results.append(item)

    # 覆盖度：所有未被任何等式匹配覆盖的 '=' 都要提示，避免静默漏报
    uncovered = []
    for em in RE_EQ_MARK.finditer(norm):
        p = em.start()
        if not any(a <= p < b for a, b in covered):
            line, col = offset_to_linecol(line_starts, p)
            snippet = text[max(0, p - 24):p + 24].replace("\n", "\\n")
            uncovered.append({"line": line, "col": col, "snippet": snippet})

    ok_count = sum(1 for r in results if r["ok"])
    return {
        "file": path,
        "total": len(results),
        "ok": ok_count,
        "failed": len(results) - ok_count,
        "equations": results,
        "eq_marks": len(list(RE_EQ_MARK.finditer(norm))),
        "uncovered_eq_marks": uncovered,
        "coverage_warning": bool(uncovered),
        "all_ok": len(results) > 0 and ok_count == len(results) and not uncovered,
        "no_equation_found": len(results) == 0,
    }


# ---------------------------------------------------------------------------
# 报告组装 / 输出
# ---------------------------------------------------------------------------

def build_report(path, ledger_path, raw, as_json, max_para, allow_variant):
    line_starts = make_line_index(raw)
    body, body_offset, header = strip_header(raw)
    banned = scan_banned(body, body_offset, line_starts, allow_variant)
    hanzi = count_hanzi(body)
    amounts = extract_amounts(body, body_offset, line_starts)
    paras = paragraph_stats(body, max_para)
    hook = hook_report(body)
    times = time_warnings(body, body_offset, line_starts)
    ledger = None
    if ledger_path:
        ledger_text = read_text(ledger_path)
        ledger = check_ledger(ledger_text, ledger_path, make_line_index(ledger_text))

    blocking, warnings = [], []
    if hanzi["total"] == 0:
        blocking.append("空文件或正文零汉字")
    if banned["count"]:
        blocking.append(f"禁词命中 {banned['count']} 处（含标点变体 {banned['variant_count']} 处）")
    if ledger:
        if ledger["failed"]:
            blocking.append(f"账本等式 {ledger['failed']} 条不成立或无法解析")
        if ledger["no_equation_found"]:
            warnings.append("账本文件中未解析出任何等式，请确认账本格式")
        if ledger["coverage_warning"]:
            warnings.append(f"账本有 {len(ledger['uncovered_eq_marks'])} 个等号未被解析为等式（疑似格式问题）")
    if paras["overlong"]:
        warnings.append(f"{len(paras['overlong'])} 个段落超过 {max_para} 汉字")
    if times["suspicious"]:
        warnings.append(f"{times['suspicious']} 处「凌晨」未接具体时刻，需人工确认")
    if header["notes"]:
        warnings.extend(header["notes"])

    exit_code = 1 if blocking else 0
    return {
        "version": VERSION,
        "file": path,
        "status": "fail" if blocking else "pass",
        "exit_code": exit_code,
        "header": header,
        "hanzi": hanzi,
        "banned": banned,
        "amounts": amounts,
        "paragraphs": paras,
        "hook": hook,
        "time_warnings": times,
        "ledger": ledger,
        "warnings": warnings,
        "blocking": blocking,
    }


def print_human(r):
    emit(f"文件: {r['file']}")
    h = r["header"]
    emit(f"文件头: front_matter={'剥离' if h['front_matter_stripped'] else '无/未剥离'}"
         f"  校订记录标题行={h['revision_heading_line']}")
    z = r["hanzi"]
    emit(f"汉字数: {z['total']}（基本区 {z['basic']} / 扩展A {z['ext_a']}"
         f" / 兼容区 {z['compat']} / 扩展B+ {z['ext_b_plus']} / 〇及其他 {z['other_including_ling']}）")
    b = r["banned"]
    if b["count"]:
        emit(f"禁用词命中 (BLOCKING): 共 {b['count']} 处（精确 {b['exact_count']} / 标点变体 {b['variant_count']}）")
        for x in b["hits"]:
            tag = " [标点变体]" if x["variant"] else ""
            ov = (" 重叠短词=" + ",".join(x["overlaps"])) if x["overlaps"] else ""
            emit(f"  行{x['line']}列{x['col']}  {x['word']}{tag}{ov}")
    else:
        emit("禁用词: 0 命中 ✓")
    a = r["amounts"]
    emit(f"金额/数字提取: {a['count']} 处（判定为金额 {a['amount_count']}，其余为普通数字）")
    for x in a["items"]:
        if x["is_amount"]:
            emit(f"  行{x['line']}列{x['col']}  {x['raw']} -> {x['value']} [{x['kind']}]")
    p = r["paragraphs"]
    emit(f"段落: {p['count']} 段，均值 {p['mean']} / 中位数 {p['median']} / 最大 {p['max']} 汉字")
    for x in p["overlong"]:
        emit(f"  警告: 第 {x['paragraph_index']} 段 {x['hanzi']} 汉字 > 阈值 {x['threshold']}")
    hk = r["hook"]
    emit(f"钩子检查: 已提取前 {hk['hanzi_count']} 汉字，占位模式 "
         f"({'未接入真实规则' if hk['placeholder'] else '已接入'})，{len(hk['checks'])} 条规则待实现")
    t = r["time_warnings"]
    emit(f"时段提示: 「凌晨」共 {t['total']} 处，其中疑似误用 {t['suspicious']} 处")
    for x in t["items"]:
        if x["verdict"] == "suspicious":
            emit(f"  行{x['line']}列{x['col']} 「凌晨{x['context']}」需人工确认")
    lg = r["ledger"]
    if lg:
        emit(f"\n账本等式校验 ({lg['file']}): 共 {lg['total']} 条，"
             f"通过 {lg['ok']}，失败 {lg['failed']}，等号总数 {lg['eq_marks']}")
        for e in lg["equations"]:
            flag = "✓" if e["ok"] else "✗ BLOCKING"
            extra = e["error"] or e["note"]
            emit(f"  {flag} 行{e['line']}  {e['normalized']}"
                 f"  (左={e['lhs_value']}, 右={e['rhs_value']}) {extra}")
        for u in lg["uncovered_eq_marks"]:
            emit(f"  ! 未解析的等号 行{u['line']}列{u['col']}: ...{u['snippet']}...")
    for w in r["warnings"]:
        emit(f"警告: {w}")
    emit("\n结论: " + ("通过 ✓" if r["exit_code"] == 0 else "阻断 ✗（修正后重跑）"))


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    as_json = "--json" in argv
    parser = argparse.ArgumentParser(
        prog="qc_check.py",
        description="小说校订校验 v2：禁词 / 汉字 / 金额 / 段落 / 钩子占位 / 账本等式",
    )
    parser.add_argument("file", help="正文 .md 文件")
    parser.add_argument("--ledger", metavar="LEDGER", help="账本 .md 文件")
    parser.add_argument("--json", action="store_true", dest="as_json", help="输出结构化 JSON 报告")
    parser.add_argument("--max-para", type=int, default=800, metavar="N",
                        help="过长段落阈值（汉字数），默认 800")
    parser.add_argument("--no-variant", action="store_true",
                        help="关闭「禁词被标点拆开」的变体检测")
    try:
        args = parser.parse_args(argv)
    except SystemExit:
        if as_json:
            print(json.dumps({"version": VERSION, "status": "error", "exit_code": 2,
                              "error": "参数错误（详见 stderr）"}, ensure_ascii=False))
        return 2

    try:
        raw = read_text(args.file)
        report = build_report(
            args.file, args.ledger, raw, args.as_json,
            args.max_para, not args.no_variant,
        )
    except QCError as exc:
        return emit_error(str(exc), args.as_json)
    except (OSError, UnicodeError) as exc:
        return emit_error(f"IO 错误: {exc}", args.as_json)

    if args.as_json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print_human(report)
    return report["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
