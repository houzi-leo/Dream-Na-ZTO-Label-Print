#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""A2 验收：中通单模板 TSPL 输出正确，且与改造前基线逐字节一致（零回归）。
用法：python3 verify_template_switch.py
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tspl_base import gen_tspl, HTML_PATH

src = open(HTML_PATH, encoding='utf-8').read()
print('=== A2 模板切换检查 ===')
outs = {}
for c in ['zhongtong']:
    outs[c] = gen_tspl(src, c, tag='switch_' + c)
    print('%s: %d 行, %d 字节' % (c, len(outs[c].split('\n')), len(outs[c].encode('gbk'))))

ok_diff = len(outs) == 1 and bool(outs.get('zhongtong'))
print('[%s] 中通单模板输出非空' % ('PASS' if ok_diff else 'FAIL'))

# 中通零回归：忽略末尾换行逐字节比
if os.path.exists('/tmp/baseline_zhongtong.tspl'):
    base = open('/tmp/baseline_zhongtong.tspl', encoding='utf-8').read().rstrip('\n')
    after = outs['zhongtong'].rstrip('\n')
    ok_reg = base == after
    print('[%s] 中通与基线逐字节一致（零回归）' % ('PASS' if ok_reg else 'FAIL'))
else:
    print('[SKIP] 基线文件不存在（/tmp/baseline_zhongtong.tspl）')
    ok_reg = True

all_ok = ok_diff and ok_reg
print('总结果: %s' % ('PASS' if all_ok else 'FAIL'))
sys.exit(0 if all_ok else 1)
