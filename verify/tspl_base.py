#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""公共：从 面单生成器.html 抽取函数，注入 mock 数据，用 headless Chrome 生成 TSPL。
供 lint / 渲染器 / 验收脚本共用，避免各写一套抽取逻辑。"""
import re, subprocess, os, html as H

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HTML_PATH = os.path.join(ROOT, '面单生成器.html')
CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'

MOCK = {
    'f-billcode': '73741667784609', 'f-sortcode': '101-G6 074', 'f-route': '广州转',
    'f-date': '2026/12/09', 'f-sendcode': '8398', 'f-item': '数码产品',
    'f-sname': '陈*婷子', 'f-sphone': '13800000004', 'f-saddr': '示例省份示例市岳麓区桐梓坡西路xx号',
    'f-rname': '王五', 'f-rphone': '13800000003', 'f-raddr': '北京市朝阳区示例路2号'
}


def extract_func(src, name):
    m = re.search(r'function ' + name + r'\([^)]*\)\s*\{', src)
    if not m:
        return ''
    i = src.index('{', m.start())
    depth = 0
    for j in range(i, len(src)):
        if src[j] == '{':
            depth += 1
        elif src[j] == '}':
            depth -= 1
            if depth == 0:
                return src[m.start():j + 1]
    return ''


def build_tspl_html(src, courier='zhongtong', mock=None):
    """构造可在 Chrome 里跑出 TSPL 的 HTML。courier 参数注入到 window.__courier。"""
    funcs = '\n'.join(filter(None, [extract_func(src, n) for n in
                       ['groupBill', 'wrapChars', 'esc', 'buildNativeTspl',
                        'buildTsplFromTable', 'buildTsplForCourier']]))
    # 模板表与字体宽度表是 buildTsplFromTable 的依赖，必须一并注入
    m = re.search(r'var FONT_W_JS\s*=.*?;\s*var TEMPLATES\s*=\s*\{', src)
    tm = re.search(r'(var FONT_W_JS\s*=.*?;\s*var TEMPLATES\s*=\s*\{.*?\n  \};)', src, re.S)
    if tm:
        funcs = tm.group(1) + '\n' + funcs
    import json
    f = json.dumps(mock or MOCK, ensure_ascii=False)
    return '''<!DOCTYPE html><html><head><meta charset="UTF-8"></head><body>
<div id="tsplout" style="display:none"></div>
<script>
window.__courier = %s;
var F = %s;
function getVal(id){ return F[id]||''; }
function displayVal(k,v,t){ return v; }
%s
document.getElementById('tsplout').textContent =
  (typeof buildTsplForCourier === 'function')
    ? buildTsplForCourier(window.__courier)
    : buildNativeTspl();
</script></body></html>''' % (json.dumps(courier), f, funcs)


def gen_tspl(src, courier='zhongtong', mock=None, tag=''):
    page = build_tspl_html(src, courier, mock)
    pf = '/tmp/_tspl_%s.html' % (tag or courier)
    with open(pf, 'w', encoding='utf-8') as fh:
        fh.write(page)
    if not os.path.exists(CHROME):
        raise RuntimeError('Chrome 不存在: ' + CHROME)
    dom = subprocess.run(
        [CHROME, '--headless', '--disable-gpu', '--no-sandbox',
         '--virtual-time-budget=3000', '--dump-dom', 'file://' + pf],
        capture_output=True, text=True).stdout
    m = re.search(r'<div id="tsplout"[^>]*>(.*?)</div>', dom, re.S)
    return H.unescape(m.group(1)) if m else ''


if __name__ == '__main__':
    import sys
    src = open(HTML_PATH, encoding='utf-8').read()
    out = gen_tspl(src, tag='baseline')
    print(out)
