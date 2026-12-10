#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""qc_gate.py v3 —— 发布门禁（2026-12-10 千问+WorkBuddy 对抗审查后落地）

在 qc_check.py v2（禁词/汉字/金额/等式）之上新增：
  1. 字数分级：<=3500 PASS；3501-3800 WARN（压缩重写）；>3800 BLOCK（打回重生成，
     禁止简单裁剪发布）；<2000 WARN（过短补写）。
  2. 导语检查：首段汉字 <=100（>110 WARN，>130 BLOCK）、句数 <=5（>5 WARN）。
  3. 「——不对」式自我纠正计数：>1 WARN。
  4. 代词方向：我叫/名叫捕获名 != 主角 -> BLOCK；同名人物他/她混用 -> WARN；
     「他把…给他」同代词施受 -> WARN。
  5. 账本锚点 L1/L2：--anchors "46次,2019年,38000元" 时，锚点值必须出现（L1），
     「共/一共/总计/累计/限/最多」语境下同单位数值必须等于锚点（L2）。
     未给锚点时输出单位-数值清单供人工核对。
  6. [QC] 自报校验块：解析模型自报 {han}{ledger}{name}{selfcorrect}{endhook}，
     与脚本实测、合同声明三方比对；自报行从正文剥离不计字数。
  7. 跨篇人名撞名：--batch-dir 时对整批文件抽取候选人名，同批 >=2 篇出现
     且频次 >=3 -> BLOCK；与全局注册表 name_registry.json 比对 -> WARN。

用法：
  python3 qc_gate.py 正文.md [--protagonist 谢长宁] [--anchors "7件,10年"]
  python3 qc_gate.py --batch-dir 批量开头25/ [--build-registry]

退出码：0 通过 / 1 阻断 / 2 用法或 IO 错误。仅依赖标准库 + 同目录 qc_check.py。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import qc_check as qc  # noqa: E402

REGISTRY_PATH = Path(__file__).resolve().parent / "name_registry.json"

HAN = qc.RE_HANZI_ALL
SURNAMES = "赵钱孙李周吴郑王冯陈褚卫蒋沈韩杨朱秦尤许何吕施张孔曹严华金魏陶姜戚谢邹喻柏水窦章云苏潘葛奚范彭郎鲁韦昌马苗凤花方俞任袁柳酆鲍史唐费廉岑薛雷贺倪汤滕殷罗毕郝邬安常乐于时傅皮卞齐康伍余元卜顾孟平黄和穆萧尹姚邵湛汪祁毛禹狄米贝明臧计伏成戴谈宋茅庞熊纪舒屈项祝董梁杜阮蓝闵席季麻强贾路娄危江童颜郭梅盛林刁钟徐邱骆高夏蔡田樊胡凌霍虞万支柯昝管卢莫经房裘缪干解应宗丁宣贲邓郁单杭洪包诸左石崔吉钮龚程嵇邢滑裴陆荣翁荀羊於惠甄曲家封芮羿储靳汲邴糜松井段富巫乌焦巴弓牧隗山谷车侯宓蓬全郗班仰秋仲伊宫宁仇栾暴甘钭厉戎祖武符刘景詹束龙叶幸司韶郜黎蓟薄印宿白怀蒲邰从鄂索咸籍赖卓蔺屠蒙池乔阴鬱胥能苍双闻莘党翟谭贡劳逄姬申扶堵冉宰郦雍郤璩桑桂濮牛寿通边扈燕冀郏浦尚农温别庄晏柴瞿阎充慕连茹习宦艾鱼容向古易慎戈廖庾终暨居衡步都耿满弘匡国文寇广禄阙东欧殳沃利蔚越夔隆师巩厍聂晁勾敖融冷訾辛阚那简饶空曾毋沙乜养鞠须丰巢关蒯相查后荆红游竺权逯盖益桓公"
NAME_STOP = {"我们", "他们", "她们", "你们", "自己", "对方", "警察", "医生", "老师",
             "同学", "父亲", "母亲", "哥哥", "姐姐", "弟弟", "妹妹", "男人", "女人",
             "老人", "少年", "女孩", "男孩", "所有人", "每个人", "大家", "众人"}
RE_NAME_VERB = re.compile(
    r"([" + SURNAMES + r"][\u4e00-\u9fff]{1,2})(?=说|问|道|看着|抬头|皱眉|冷笑|沉默|点头|摇头|转身|走进|站在|开口|盯着|笑道|喊道)"
)
RE_NAME_INTRO = re.compile(r"(?<![\u4e00-\u9fff])(?:我叫|名叫|叫做)([\u4e00-\u9fff]{2,3})")
RE_QC_BLOCK = re.compile(
    r"\[QC\]\{han=(\d+)\}\{ledger=([^}]*)\}\{name=([^}]*)\}\{selfcorrect=(\d+)\}\{endhook=(ok|no)\}"
)
RE_SELF_CORRECT = re.compile(r"——不对|—不对|(?<=[。！？])不对，|(?<=，)不对，")
UNITS = ["次", "年", "天", "小时", "分钟", "秒", "万", "元", "块", "斤", "两", "层",
         "件", "颗", "户", "人", "岁", "米", "厘米", "平米", "平方米", "公斤", "克",
         "针", "句", "字", "倍", "成", "分", "号", "位", "名", "条", "张", "把", "碗",
         "项", "段", "轮", "道", "根", "盒", "户", "瓶", "口", "盏", "支", "颗", "枚", "份", "桩", "笔"]
TOTAL_CTX = ("共", "一共", "总计", "累计", "上限", "最多", "合计", "总共")


def count_han(text):
    return sum(1 for _ in HAN.finditer(text))


def strip_qc_block(body):
    m = RE_QC_BLOCK.search(body)
    if not m:
        return body, None
    info = {"han": int(m.group(1)), "ledger": m.group(2), "name": m.group(3),
            "selfcorrect": int(m.group(4)), "endhook": m.group(5)}
    return body[:m.start()] + body[m.end():], info


def extract_names(body):
    counts = {}
    for m in RE_NAME_VERB.finditer(body):
        name = m.group(1)
        if name in NAME_STOP or len(name) < 2:
            continue
        if name[1] in "岁年月日那的了是在有和与被把给对从到就都也还又很这那":
            continue
        counts[name] = counts.get(name, 0) + 1
    for m in RE_NAME_INTRO.finditer(body):
        name = m.group(1)
        if name not in NAME_STOP and body.count(name) >= 3:
            counts[name] = counts.get(name, 0) + 3
    return {n: c for n, c in counts.items() if c >= 2}


CN_NUM = {"零": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7,
          "八": 8, "九": 9, "十": 10, "十一": 11, "十二": 12, "十三": 13, "十四": 14,
          "十五": 15, "十六": 16, "十七": 17, "十八": 18, "十九": 19, "二十": 20}


def unit_inventory(body):
    inv = {}
    for unit in UNITS:
        vals = {}
        pat = re.compile(r"(\d[\d,]*\.?\d*)\s*" + unit)
        for m in pat.finditer(body):
            if m.start() > 0 and body[m.start() - 1] == "第":
                continue
            v = m.group(1).replace(",", "")
            ctx = re.split(r"[，。；、！？]", body[max(0, m.start() - 10):m.start()])[-1]
            vals.setdefault(v, []).append(any(k in ctx for k in TOTAL_CTX))
        cn_pat = re.compile(r"([一二两三四五六七八九十]{1,3})\s*" + unit)
        for m in cn_pat.finditer(body):
            if m.start() > 0 and body[m.start() - 1] == "第":
                continue
            v = CN_NUM.get(m.group(1))
            if v is None:
                continue
            ctx = re.split(r"[，。；、！？]", body[max(0, m.start() - 10):m.start()])[-1]
            vals.setdefault(str(v), []).append(any(k in ctx for k in TOTAL_CTX))
        if vals:
            inv[unit] = vals
    return inv


def check_anchors(body, anchors):
    findings = []
    inv = unit_inventory(body)
    for raw in anchors:
        m = re.match(r"(\d[\d,]*\.?\d*)\s*(.+)$", raw.strip())
        if not m:
            findings.append(("WARN", f"锚点格式无法解析：{raw}"))
            continue
        value, unit = m.group(1).replace(",", ""), m.group(2)
        vals = inv.get(unit, {})
        if value not in vals:
            findings.append(("BLOCK", f"L1 锚点未出现：合同 {raw}，正文同单位数值={sorted(vals) or '无'}"))
            continue
        conflicts = [v for v, flags in vals.items() if v != value and any(flags)]
        if conflicts:
            findings.append(("BLOCK", f"L2 锚点冲突：合同 {raw}，总量语境出现 {conflicts}"))
    return findings


def check_pronouns(body, protagonist):
    findings = []
    for m in RE_NAME_INTRO.finditer(body):
        name = m.group(1)
        if protagonist and name != protagonist:
            findings.append(("BLOCK", f"人称守恒：正文自称「{name}」≠ 合同主角「{protagonist}」"))
    names = extract_names(body)
    for name in names:
        pronouns = set()
        for m in re.finditer(re.escape(name) + r"[^。！？\n]{0,20}?(他|她|它)", body):
            pronouns.add(m.group(1))
        if "他" in pronouns and "她" in pronouns:
            findings.append(("WARN", f"代词混用：「{name}」后 20 字内同时出现他/她"))
    for m in re.finditer(r"(他|她)(?:把|将).{1,20}?(?:给|递给|交给|推给|塞给)(他|她)", body):
        if m.group(1) == m.group(2):
            findings.append(("WARN", f"施受同代词：「{m.group(0)}」疑似方向错误"))
    return findings


def check_intro(body):
    findings = []
    first = re.split(r"\n\s*\n", body.strip())[0] if body.strip() else ""
    han = count_han(first)
    sentences = len(re.findall(r"[。！？]", first))
    if han > 130:
        findings.append(("BLOCK", f"导语 {han} 汉字 >130（上限 100）"))
    elif han > 110:
        findings.append(("WARN", f"导语 {han} 汉字 >110（上限 100）"))
    if sentences > 5:
        findings.append(("WARN", f"导语 {sentences} 句 >5 句"))
    return findings


def gate_file(path, protagonist=None, anchors=None):
    raw = qc.read_text(path)
    body, _off, _meta = qc.strip_header(raw)
    body, qc_block = strip_qc_block(body)
    findings = []

    han = count_han(body)
    if han > 3800:
        findings.append(("BLOCK", f"字数 {han} >3800：打回重生成或定向压缩后重跑全 QC，禁止简单裁剪"))
    elif han > 3500:
        findings.append(("WARN", f"字数 {han} 在 3501-3800：须压缩重写"))
    elif han < 2000:
        findings.append(("WARN", f"字数 {han} <2000：过短，须补写"))

    findings += check_intro(body)

    sc = len(RE_SELF_CORRECT.findall(body))
    if sc > 1:
        findings.append(("WARN", f"「——不对」式自我纠正 {sc} 次 >1"))

    findings += check_pronouns(body, protagonist)

    if anchors:
        findings += check_anchors(body, anchors)

    if qc_block:
        if protagonist and qc_block["name"] != protagonist:
            findings.append(("BLOCK", f"[QC] 自报主角「{qc_block['name']}」≠ 合同「{protagonist}」"))
        if abs(qc_block["han"] - han) > max(200, han * 0.1):
            findings.append(("WARN", f"[QC] 自报汉字 {qc_block['han']} 与实测 {han} 偏差过大"))
        if qc_block["selfcorrect"] != sc:
            findings.append(("WARN", f"[QC] 自报纠正次数 {qc_block['selfcorrect']} ≠ 实测 {sc}"))
        if qc_block["endhook"] != "ok":
            findings.append(("BLOCK", "[QC] 自报结尾卡点未落位"))
    else:
        findings.append(("WARN", "无 [QC] 自报校验块（新合同要求输出）"))

    return {"file": str(path), "hanzi": han, "names": extract_names(body),
            "unit_inventory": {u: sorted(v) for u, v in unit_inventory(body).items()},
            "findings": findings}


def collision_check(results, registry):
    findings = []
    seen = {}
    for r in results:
        for name, cnt in r["names"].items():
            if cnt >= 3:
                seen.setdefault(name, []).append(r["file"])
    for name, files in seen.items():
        if len(files) >= 2:
            findings.append(("BLOCK", f"同批撞名：「{name}」出现在 {len(files)} 篇：{files}"))
        elif registry and name in registry and Path(registry[name]).name not in [Path(f).name for f in files]:
            findings.append(("WARN", f"跨批重名：「{name}」已在注册表（{registry[name]}）"))
    return findings


def build_registry(root):
    registry = {}
    for md in sorted(Path(root).glob("批量开头*/*.md")):
        if "校订记录" in md.name:
            continue
        try:
            raw = qc.read_text(str(md))
        except qc.QCError:
            continue
        body, _o, _m = qc.strip_header(raw)
        body, _q = strip_qc_block(body)
        for name, cnt in extract_names(body).items():
            if cnt >= 3 and name not in registry:
                registry[name] = str(md)
    REGISTRY_PATH.write_text(json.dumps(registry, ensure_ascii=False, indent=1), encoding="utf-8")
    return registry


def main(argv=None):
    parser = argparse.ArgumentParser(prog="qc_gate.py", description="发布门禁 v3")
    parser.add_argument("file", nargs="?", help="正文 .md 文件")
    parser.add_argument("--protagonist", help="合同主角名")
    parser.add_argument("--anchors", help="账本锚点，逗号分隔，如 46次,2019年")
    parser.add_argument("--batch-dir", help="对整批目录跑门禁+撞名检查")
    parser.add_argument("--build-registry", action="store_true", help="从 goals/ai-ai/files 重建人名注册表")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    registry = {}
    if REGISTRY_PATH.exists():
        registry = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    if args.build_registry:
        registry = build_registry(Path(__file__).resolve().parents[1])
        print(f"注册表已重建：{len(registry)} 个人名 -> {REGISTRY_PATH}")

    anchors = args.anchors.split(",") if args.anchors else None
    results, all_findings = [], []
    try:
        if args.batch_dir:
            files = sorted(p for p in Path(args.batch_dir).glob("*.md") if "校订记录" not in p.name)
            if not files:
                print("错误: 目录下无正文文件", file=sys.stderr)
                return 2
            for f in files:
                results.append(gate_file(f, args.protagonist, anchors))
            all_findings += collision_check(results, registry)
        elif args.file:
            results.append(gate_file(args.file, args.protagonist, anchors))
            all_findings += collision_check(results, registry)
        else:
            parser.print_help()
            return 2
    except qc.QCError as exc:
        print(f"错误: {exc}", file=sys.stderr)
        return 2

    blocked = False
    for r in results:
        print(f"\n== {r['file']}（{r['hanzi']} 汉字）")
        for level, msg in r["findings"]:
            print(f"  [{level}] {msg}")
            blocked = blocked or level == "BLOCK"
        if not r["findings"]:
            print("  门禁通过 ✓")
        if r["unit_inventory"]:
            print("  单位-数值清单：" + "；".join(f"{u}={v}" for u, v in r["unit_inventory"].items()))
    for level, msg in all_findings:
        print(f"[{level}] {msg}")
        blocked = blocked or level == "BLOCK"
    print("\n门禁结论: " + ("阻断 ✗" if blocked else "通过 ✓"))
    return 1 if blocked else 0


if __name__ == "__main__":
    sys.exit(main())
