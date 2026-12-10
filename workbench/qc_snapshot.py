# qc_snapshot.py — 叙事状态快照与分支试写（迭代第1轮·抖音猎取卡6，来源：InkOS 快照/世界状态维护）
# 用途：关键转折节号动笔前，对账本/伏笔/合同等状态文件打快照；分支试写不通过可回滚，合并须 qc 全绿。
# -*- coding: utf-8 -*-
"""叙事状态快照：保存/列出/恢复一篇的状态文件集。

用法：
  打快照：python3 qc_snapshot.py create 篇目目录 快照名（如 第4节转折前）
  列快照：python3 qc_snapshot.py list 篇目目录
  回滚：  python3 qc_snapshot.py restore 篇目目录 快照名
状态文件：文件名含 账本/伏笔/合同/谱线/承诺 的 .md/.json。快照存 篇目目录/快照/<快照名>/，含清单.json（文件+汉字数）。
回滚前自动把当前状态另存为 快照/回滚前自动备份-<快照名>，防误操作丢稿。
"""
from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

汉字 = re.compile(r"[一-鿿]")
状态关键词 = ("账本", "伏笔", "合同", "谱线", "承诺")


def 状态文件(篇目: Path) -> list[Path]:
    if not 篇目.is_dir():
        sys.exit(f"篇目目录不存在：{篇目}。先确认路径。")
    out = []
    for f in sorted(篇目.iterdir()):
        if f.is_file() and f.suffix in (".md", ".json") and any(k in f.name for k in 状态关键词):
            out.append(f)
    return out


def 打快照(篇目: Path, 名字: str) -> int:
    文件 = 状态文件(篇目)
    if not 文件:
        sys.exit(f"{篇目} 里没找到状态文件（文件名含 {'/'.join(状态关键词)}）。")
    目标 = 篇目 / "快照" / 名字
    if 目标.exists():
        sys.exit(f"快照「{名字}」已存在，换个名字（快照不许覆盖）。")
    目标.mkdir(parents=True)
    清单 = []
    for f in 文件:
        shutil.copy2(f, 目标 / f.name)
        清单.append({"文件": f.name, "汉字数": len(汉字.findall(f.read_text(encoding="utf-8", errors="ignore")))})
    (目标 / "清单.json").write_text(json.dumps({"快照名": 名字, "文件": 清单}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"快照「{名字}」已建：{len(文件)} 个状态文件 → {目标}")
    for x in 清单:
        print(f"  {x['文件']}（{x['汉字数']} 汉字）")
    return 0


def 列快照(篇目: Path) -> int:
    根 = 篇目 / "快照"
    if not 根.exists():
        print("还没有快照。")
        return 0
    for d in sorted(根.iterdir()):
        if d.is_dir():
            清单 = d / "清单.json"
            n = len(json.loads(清单.read_text(encoding="utf-8"))["文件"]) if 清单.exists() else "?"
            print(f"  {d.name}（{n} 个文件）")
    return 0


def 回滚(篇目: Path, 名字: str) -> int:
    源 = 篇目 / "快照" / 名字
    if not 源.exists():
        sys.exit(f"快照「{名字}」不存在，先 list 看有哪些。")
    备份名 = f"回滚前自动备份-{名字}"
    if not (篇目 / "快照" / 备份名).exists():
        打快照(篇目, 备份名)
    n = 0
    for f in 源.iterdir():
        if f.is_file() and f.name != "清单.json":
            shutil.copy2(f, 篇目 / f.name)
            n += 1
    print(f"已回滚到快照「{名字}」：恢复 {n} 个状态文件。回滚后必须重跑 qc_check 等式校验，须全绿。")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) == 4 and sys.argv[1] == "create":
        sys.exit(打快照(Path(sys.argv[2]), sys.argv[3]))
    if len(sys.argv) == 3 and sys.argv[1] == "list":
        sys.exit(列快照(Path(sys.argv[2])))
    if len(sys.argv) == 4 and sys.argv[1] == "restore":
        sys.exit(回滚(Path(sys.argv[2]), sys.argv[3]))
    sys.exit("用法：qc_snapshot.py create|restore 篇目目录 快照名 | list 篇目目录")
