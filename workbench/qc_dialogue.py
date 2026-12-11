# qc_dialogue.py — 台词盲辨抽取（迭代第2轮·抖音卡15，借鉴「台词不要千篇一律」自写）
# 从正文抽取带归属的台词，洗牌编号生成盲辨卷：审查者盲猜说话人，
# 猜对率低的人物对 = 声音同质化，须给区分（口头禅/句长/语域）后复测。
# 用法：python3 qc_dialogue.py 正文.md 人物1,人物2,人物3 [--每人 3] [--种子 7]
# 输出分两段：盲辨卷（给审查者）与答案卷（总控保管，评分收回后揭晓，与抽卡盲测同纪律）。
# 归属判定：台词前后 24 字内出现人物名 + 开口动词（说/道/问/喊…），无归属台词不入卷。
# -*- coding: utf-8 -*-
from __future__ import annotations

import argparse
import random
import re
import sys
from pathlib import Path

台词 = re.compile(r"「([^」\n]{2,120})」|“([^”\n]{2,120})”|『([^』\n]{2,120})』")
开口 = re.compile(r"(?:说|道|问|喊|叫|笑|开口|低声|冷声|沉声|怒道|喃喃|答|应声|嘟囔)")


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


def 抽台词(文本: str, 人物: list[str], 含弱归属: bool = False):
    """返回 [(人物, 台词, 强弱), ...]。强归属=「名+开口动词」紧贴引号；
    弱归属（--含弱归属 时启用）=上一段只出现一个候选人物名，推断为其台词，
    第一人称裸台词篇常用此式，答案卷须总控逐条核对后才可出卷。"""
    段落 = [p.strip() for p in re.split(r"\n\s*\n", 文本) if p.strip()]
    出 = []
    for pi, 段 in enumerate(段落):
        for m in 台词.finditer(段):
            句 = next(g for g in m.groups() if g)
            前窗 = 段[max(0, m.start() - 30):m.start()]
            后窗 = 段[m.end():m.end() + 30]
            归属, 强弱 = None, "强"
            for 名 in 人物:
                if re.search(re.escape(名) + r"[^「」“”\n]{0,8}" + 开口.pattern + r"[^「」“”\n]{0,4}[：:]?\s*$", 前窗):
                    归属 = 名
                    break
            if 归属 is None:
                for 名 in 人物:
                    if re.match(r"\s*" + re.escape(名) + r"[^「」“”\n。]{0,8}" + 开口.pattern, 后窗):
                        归属 = 名
                        break
            if 归属 is None and 含弱归属 and pi > 0:
                上段 = 段落[pi - 1]
                if not 台词.search(上段):
                    非我 = [名 for 名 in 人物 if 名 != "我" and 名 in 上段]
                    if len(非我) == 1:
                        归属, 强弱 = 非我[0], "弱"
                    elif not 非我 and ("她" in 上段 or "他" in 上段):
                        for 回 in range(pi - 2, max(pi - 5, -1), -1):
                            找到 = [名 for 名 in 人物 if 名 != "我" and 名 in 段落[回]]
                            if 找到:
                                归属, 强弱 = 找到[-1], "弱"
                                break
                    elif not 非我 and "我" in 人物 and "我" in 上段:
                        归属, 强弱 = "我", "弱"
            if 归属:
                出.append((归属, 句.strip(), 强弱))
    return 出


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("正文")
    ap.add_argument("人物", help="逗号分隔的人物名")
    ap.add_argument("--每人", type=int, default=3)
    ap.add_argument("--种子", type=int, default=7)
    ap.add_argument("--含弱归属", action="store_true", help="纳入邻段推断的弱归属台词（答案卷须总控逐条核对）")
    a = ap.parse_args()
    人物 = [x.strip() for x in a.人物.split(",") if x.strip()]
    台词表 = 抽台词(读文本(a.正文), 人物, a.含弱归属)
    按人: dict[str, list[str]] = {}
    弱数 = 0
    for 名, 句, 强弱 in 台词表:
        if 强弱 == "弱":
            弱数 += 1
        按人.setdefault(名, [])
        if 句 not in 按人[名]:
            按人[名].append(句)
    print("台词归属统计：" + "；".join(f"{名} {len(按人.get(名, []))} 句" for 名 in 人物) + (f"（含弱归属 {弱数} 句，答案卷须逐条核对）" if 弱数 else ""))
    卷 = []
    for 名 in 人物:
        卷 += [(名, 句) for 句 in 按人.get(名, [])[:a.每人]]
    if len(卷) < 4:
        print("[WARN] 可归属台词不足 4 句，盲辨无判定力——检查人物名是否与正文一致，或台词归属写法是否缺失")
        return 0
    random.Random(a.种子).shuffle(卷)
    print("\n===== 盲辨卷（给审查者：逐句猜说话人，并写一句依据）=====")
    for i, (_名, 句) in enumerate(卷, start=1):
        print(f"{i}. 「{句}」")
    print("\n===== 答案卷（总控保管，评分收回后揭晓）=====")
    for i, (名, _句) in enumerate(卷, start=1):
        print(f"{i}. {名}")
    判定线 = 1 / max(len(人物), 1) + 0.25
    print(f"\n判定（样本 {len(卷)} 句、人物 {len(人物)} 人，随机基线 {1/max(len(人物),1):.0%}）：样本 ≥9 句且每人 ≥3 句才判定；猜对率 <{判定线:.0%} 或某人物对互猜错 ≥2 次 = 声音同质化，给区分（口头禅/句长/语域/称呼习惯）改后复测。样本不足只报告不判定。定位：头牌篇必跑、其余每批抽 1 篇离线抽检，不逐篇入门禁。")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
