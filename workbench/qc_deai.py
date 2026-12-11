# -*- coding: utf-8 -*-
"""降AI量化定位：比喻密度(精口径)/句长CV/破折号/章尾类型/不是X是Y/短句机械节奏。
来源：GitHub lingyu9495-source/agent-skills novel-deai-detector (MIT) 番茄量化定位法。
用法：python3 qc_deai.py <文件> [文件...]"""
import re, sys, statistics
FIXED = r'画像|如果|如何|比如|例如|假如|如若|何如|就算|好像|好比|诸如|譬如|犹如'
def han(s): return len(re.findall(r'[一-鿿]', s))
def analyze(path):
    t = open(path, encoding='utf-8').read()
    body = re.sub(r'^#.*$', '', t, flags=re.M)
    wc = han(body)
    if wc == 0: return
    t2 = re.sub(FIXED, '', body)
    sims = len(re.findall(r'像|如|仿佛|好似|如同|宛如', t2))
    simd = sims * 1000 / wc
    sents = [s for s in re.split(r'[。！？]', body) if han(s)]
    lens = [han(s) for s in sents]
    cv = statistics.pstdev(lens) / (sum(lens)/len(lens)) if len(lens) > 1 else 0
    dash = len(re.findall(r'——', body))
    notx = len(re.findall(r'不是[^，。！？]{1,12}[，,]?是', body))
    short = sum(1 for L in lens if L <= 12) / max(len(lens),1) * 100
    tail = body.strip()[-120:]
    if '？' in tail[-30:]: tt = '设问'
    elif '」' in tail[-20:] or '"' in tail[-20:] or '”' in tail[-20:]: tt = '对话'
    elif re.search(r'[像如灯火夜风雾影光纸钱烛香灭暗冷]', tail[-25:]): tt = '意象'
    elif re.search(r'[走去推开握抱笑哭站坐转回跑跪]', tail[-25:]): tt = '动作'
    else: tt = '其他'
    flags = []
    if simd >= 7: flags.append(f'比喻密度{simd:.1f}/千字≥7 刺头')
    elif simd > 6: flags.append(f'比喻密度{simd:.1f} 偏高')
    if cv < 0.45: flags.append(f'句长CV{cv:.3f}<0.45 节奏太均匀')
    if notx * 1000 / wc > 3: flags.append(f'「不是X是Y」{notx}处偏密')
    print(f"{path.split('/')[-1]}: {wc}字 比喻密度{simd:.1f}/千字 句长CV{cv:.3f} 破折号{dash} 不是X是Y{notx} 短句{short:.0f}% 章尾={tt} {'⚠ '+'；'.join(flags) if flags else '✓ 量化项过线'}")
for p in sys.argv[1:]:
    analyze(p)
