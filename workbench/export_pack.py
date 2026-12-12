#!/usr/bin/env python3
"""投稿包导出：定稿全文 → 投稿包目录（TXT 正文 + 投稿信息页），导出前跑禁词复核。

用法：python3 export_pack.py <篇名目录> [全文合集文件名]
默认读取 <篇名目录>/04-全文合集.md，输出到 <篇名目录>/投稿包/。
连续性拦截（迭代第3轮双审 B1）：篇目目录内有连续性登记表（连续性登记表.md/登记表.md）时，
导出前先跑 qc_continuity；结论 BLOCK 或 COVERAGE_HOLD 一律拦截、不写投稿包（退出码透传 1/3）。
校订记录中出现 COVERAGE_HOLD 同样拦截。无登记表时打印警告继续（总控口径：缺登记表按
COVERAGE_HOLD 处理、不得投稿，见 skill；脚本不替总控豁免）。
"""
import os, re, subprocess, sys

BANNED = ["不禁", "仿佛", "嘴角勾起", "心中一紧", "深吸一口气", "空气凝固",
          "时间静止", "嘴角勾起一抹", "不由得", "心头一震", "瞳孔骤缩", "浑身一震"]

def hanzi(s):
    return len(re.findall(r"[\u4e00-\u9fff]", s))

def main():
    if len(sys.argv) < 2:
        print("用法：python3 export_pack.py <篇名目录> [全文合集文件名]")
        return
    d = os.path.abspath(sys.argv[1].rstrip("/"))
    fname = sys.argv[2] if len(sys.argv) > 2 else "04-全文合集.md"
    src = os.path.join(d, fname)
    if not os.path.exists(src):
        print(f"找不到 {src}")
        return
    # B1 打包拦截：连续性未判定（COVERAGE_HOLD）或 BLOCK 时不导出
    rec_path = os.path.join(d, "05-校订记录.md")
    if os.path.exists(rec_path) and "COVERAGE_HOLD" in open(rec_path, encoding="utf-8").read():
        print("拦截：校订记录含 COVERAGE_HOLD（连续性未判定），补覆盖重跑至 PASS 后再打包。未写投稿包。")
        return 3
    registry = next((os.path.join(d, n) for n in ("连续性登记表.md", "登记表.md")
                     if os.path.exists(os.path.join(d, n))), None)
    if registry:
        qc = os.path.join(os.path.dirname(os.path.abspath(__file__)), "qc_continuity.py")
        r = subprocess.run([sys.executable, qc, src, registry],
                           capture_output=True, text=True, encoding="utf-8")
        print(r.stdout.strip())
        if r.returncode in (1, 3):
            print(f"拦截：qc_continuity 结论{'BLOCK' if r.returncode == 1 else 'COVERAGE_HOLD'}，未写投稿包。")
            return r.returncode
    else:
        print("[警告] 篇目目录无连续性登记表，未跑 qc_continuity；按 skill 口径缺登记表=COVERAGE_HOLD，不得投稿，先补登记表跑至 PASS。")
    text = open(src, encoding="utf-8").read()
    lines = text.split("\n")
    title = ""
    if lines and lines[0].startswith("《"):
        title = lines[0].strip()
        text = "\n".join(lines[1:]).lstrip("\n")
    hits = {w: text.count(w) for w in BANNED if text.count(w)}
    total = hanzi(text)
    out = os.path.join(d, "投稿包")
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "正文.txt"), "w", encoding="utf-8") as f:
        f.write((title + "\n\n" if title else "") + text)
    paypoint = "（按校订记录填写）"
    rec = os.path.join(d, "05-校订记录.md")
    if os.path.exists(rec):
        rec_text = open(rec, encoding="utf-8").read()
        m = re.search(r"付费点：\s*(.+?)，位于全文第\s*([\d,]+)\s*汉字处\s*=\s*(\d+(?:\.\d+)?)\s*%",
                      rec_text)
        if m:
            paypoint = (f"{m.group(1).strip()}，全文第 {m.group(2)} 汉字处 = {m.group(3)}%"
                        "（签约上架时在此截断）")
        else:
            m = re.search(r"付费卡点\s*(.+?)\s*(\d+(?:\.\d+)?)\s*%", rec_text)
            if m:
                paypoint = f"{m.group(1).strip()}，全文 {m.group(2)}%（签约上架时在此截断）"
    info = [
        f"标题：{title or os.path.basename(d)}",
        f"汉字数：{total}",
        f"禁用词复核：{'0 命中 ✓' if not hits else hits}",
        f"付费点位置：{paypoint}",
        "导语：（按定稿填写）",
        "梗概：（300 字内，投稿时填写）",
        "标签：（投稿时填写）",
    ]
    with open(os.path.join(out, "投稿信息页.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(info) + "\n")
    print(f"投稿包已导出：{out}/（正文.txt + 投稿信息页.md）")
    print(f"汉字数 {total}；禁用词 {'0 命中 ✓' if not hits else hits}")

if __name__ == "__main__":
    sys.exit(main() or 0)
