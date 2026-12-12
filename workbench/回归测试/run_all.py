# run_all.py — 工作台冒烟/回归测试（迭代第1轮·抖音猎取卡13）
# 每次迭代（新插件/改脚本/换规则）后跑：固定夹具 + 期望结果，退化即报错。
# 用法：python3 回归测试/run_all.py（在工作台目录运行）
# -*- coding: utf-8 -*-
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

根 = Path(__file__).resolve().parent.parent
夹具 = Path(__file__).resolve().parent / "夹具"


def 跑(命令: list[str]) -> tuple[int, str]:
    r = subprocess.run([sys.executable] + 命令, cwd=根, capture_output=True, text=True, encoding="utf-8")
    return r.returncode, r.stdout + r.stderr


用例 = [
    # (名称, 命令, 期望退出码, 输出须含)
    ("qc_protected 拦截被改数字", ["qc_protected.py", "回归测试/夹具/正文-干净.md", "回归测试/夹具/受保护清单.md"], 1, "九十九万"),
    ("qc_assert 确定性全过+MANUAL", ["qc_assert.py", "回归测试/夹具/正文-干净.md", "回归测试/夹具/断言清单.md"], 0, "MANUAL"),
    ("qc_rewrite 短文本换词只WARN", ["qc_rewrite.py", "回归测试/夹具/正文-干净.md", "回归测试/夹具/改后-换词.md"], 0, "原地换词"),
    ("qc_rewrite 长文本换词BLOCK", ["qc_rewrite.py", "回归测试/夹具/正文-长.md", "回归测试/夹具/改后-长换词.md"], 1, "原地换词"),
    ("qc_rewrite 润色模式不BLOCK", ["qc_rewrite.py", "回归测试/夹具/正文-长.md", "回归测试/夹具/改后-长换词.md", "--polish"], 0, "WARN"),
    ("qc_protected 标点改动拦截", ["qc_protected.py", "回归测试/夹具/正文-标点改动.md", "回归测试/夹具/受保护清单-标点.md"], 1, "FAIL"),
    ("qc_assert 正则同义词组", ["qc_assert.py", "回归测试/夹具/正文-干净.md", "回归测试/夹具/断言清单-正则.md"], 0, "PASS"),
    ("qc_rewrite 放行实质改动", ["qc_rewrite.py", "回归测试/夹具/正文-干净.md", "回归测试/夹具/改后-实质.md"], 0, "PASS"),
    ("qc_compliance 拦截敏感词与工程词", ["qc_compliance.py", "回归测试/夹具/正文-有问题.md"], 1, "BLOCK"),
    ("qc_compliance 放行干净稿", ["qc_compliance.py", "回归测试/夹具/正文-干净.md"], 0, "PASS"),
    ("qc_stats 腔调句式检出", ["qc_stats.py", "回归测试/夹具/正文-有问题.md"], 0, "AI 腔调句式"),
    ("qc_check 禁词检出", ["qc_check.py", "回归测试/夹具/正文-有问题.md"], None, "瞳孔骤缩"),
    ("qc_continuity 拦截死人开口/提前知情/重复段", ["qc_continuity.py", "回归测试/夹具/正文-连续性问题.md", "回归测试/夹具/连续性登记-问题.md"], 1, "提前知情"),
    ("qc_continuity 放行干净稿", ["qc_continuity.py", "回归测试/夹具/正文-连续性干净.md", "回归测试/夹具/连续性登记-干净.md"], 0, "PASS"),
    ("qc_loss 拦截数字丢失与限定词翻倍", ["qc_loss.py", "回归测试/夹具/改前-信息.md", "回归测试/夹具/改后-流失.md"], 1, "数字丢失"),
    ("qc_loss 放行保真改稿", ["qc_loss.py", "回归测试/夹具/改前-信息.md", "回归测试/夹具/改后-保真.md"], 0, "PASS"),
    ("qc_dialogue 台词归属与盲辨卷", ["qc_dialogue.py", "回归测试/夹具/正文-台词.md", "沈昭宁,柳氏,管家"], 0, "盲辨卷"),
    ("qc_stats 平台排版体检输出", ["qc_stats.py", "回归测试/夹具/正文-有问题.md"], 0, "平台排版体检"),
    ("qc_continuity 拦截物件复活+线索休眠", ["qc_continuity.py", "回归测试/夹具/正文-物件线索.md", "回归测试/夹具/连续性登记-物件线索.md"], 1, "物件复活"),
    ("qc_continuity 线索休眠WARN输出", ["qc_continuity.py", "回归测试/夹具/正文-物件线索.md", "回归测试/夹具/连续性登记-物件线索.md"], 1, "线索休眠"),
    ("qc_continuity 物件否定语境降WARN", ["qc_continuity.py", "回归测试/夹具/正文-物件线索.md", "回归测试/夹具/连续性登记-物件线索.md"], 1, "否定/试图语境"),
    # 第3轮双审 Blocker 验收（B1/B2/B3）
    ("B1 空登记旧口令结论COVERAGE_HOLD", ["qc_continuity.py", "回归测试/夹具/正文-连续性干净.md", "回归测试/夹具/登记-空口令.md"], 3, "COVERAGE_HOLD"),
    ("B1 打包拦截COVERAGE_HOLD", ["export_pack.py", "回归测试/夹具/打包拦截篇"], 3, "拦截"),
    ("B2 六件物件复活第6件仍BLOCK", ["qc_continuity.py", "回归测试/夹具/正文-物件超限.md", "回归测试/夹具/登记-物件超限.md"], 1, "物件复活：荷包"),
    ("B2 非BLOCK物件超5整表打回", ["qc_continuity.py", "回归测试/夹具/正文-物件提及超限.md", "回归测试/夹具/登记-物件超限.md"], 1, "物件登记超限打回"),
    ("B3 绑定覆盖确认有效PASS", ["qc_continuity.py", "回归测试/夹具/正文-连续性干净.md", "回归测试/夹具/登记-覆盖确认有效.md"], 0, "覆盖确认有效"),
    ("B3 复用旧篇覆盖确认不PASS", ["qc_continuity.py", "回归测试/夹具/正文-连续性干净.md", "回归测试/夹具/登记-覆盖确认复用.md"], 3, "哈希与当前正文不符"),
]


def main() -> int:
    失败 = 0
    for 名, 命令, 期望码, 须含 in 用例:
        码, 出 = 跑(命令)
        码ok = (期望码 is None) or (码 == 期望码)
        含ok = 须含 in 出
        状态 = "PASS" if (码ok and 含ok) else "FAIL"
        if 状态 == "FAIL":
            失败 += 1
        print(f"[{状态}] {名}（退出码 {码}，期望 {期望码}；须含「{须含}」：{'有' if 含ok else '无'}）")
        if 状态 == "FAIL":
            print("  输出尾部：" + 出.strip().splitlines()[-1][:120] if 出.strip() else "  无输出")
    print(f"\n回归结果：{len(用例) - 失败}/{len(用例)} 通过。")
    if 失败:
        print("结论：BLOCK —— 有用例退化，修复后再合并本轮迭代。")
        return 1
    print("结论：PASS —— 工作台脚本层无退化。")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
