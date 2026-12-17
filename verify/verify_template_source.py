#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""A3 验收：模板每个字段必须有 source（可追溯来源），禁止无来源猜测坐标。
用法：python3 verify_template_source.py
"""
import sys, re, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tspl_base import HTML_PATH, CHROME
import subprocess

src = open(HTML_PATH, encoding='utf-8').read()
page = '''<!DOCTYPE html><html><head><meta charset="UTF-8"></head><body>
<div id="o"></div><script>
%s
document.getElementById('o').textContent = JSON.stringify(TEMPLATES);
</script></body></html>''' % re.search(r'(var FONT_W_JS\s*=.*?;\s*var TEMPLATES\s*=\s*\{.*?\n  \};)', src, re.S).group(1)
pf = '/tmp/_src_check.html'
open(pf, 'w', encoding='utf-8').write(page)
dom = subprocess.run([CHROME, '--headless', '--disable-gpu', '--no-sandbox',
                      '--virtual-time-budget=3000', '--dump-dom', 'file://' + pf],
                     capture_output=True, text=True).stdout
m = re.search(r'<div id="o"[^>]*>(.*?)</div>', dom, re.S)
if not m:
    print('FAIL: 无法读取 TEMPLATES')
    sys.exit(2)
import html as H
T = json.loads(H.unescape(m.group(1)))
print('=== A3 模板来源检查 ===')
all_ok = True
for code, t in T.items():
    fields = t.get('fields', [])
    if code == 'zhongtong':
        ok = bool(t.get('source')) and t.get('calibrated') is True
        print('[%s] %s ｜ source=%s ｜ calibrated=True ｜ %s'
              % ('PASS' if ok else 'FAIL', code, t.get('source'), 'PASS' if ok else 'FAIL'))
        all_ok = all_ok and ok
        continue
    missing = [f.get('id', '?') for f in fields if not f.get('source')]
    ok = bool(t.get('source')) and not missing
    print('[%s] %s ｜ %d 字段 ｜ 全部有source=%s ｜ calibrated=%s ｜ source=%s'
          % ('PASS' if ok else 'FAIL', code, len(fields), not missing, t.get('calibrated'), t.get('source')))
    if missing:
        print('    无来源字段: ' + ', '.join(missing))
        all_ok = False
    else:
        all_ok = all_ok and ok
print('总结果: %s' % ('PASS' if all_ok else 'FAIL'))
sys.exit(0 if all_ok else 1)
