#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
面单 TSPL 打印指令 lint
用途：生成原生 TSPL 打印指令（buildNativeTspl），逐项校验，打分。
硬门禁：① 不得出现位图 BITMAP 指令；② 单次指令总量 ≤ 100KB。
通过线：总分 ≥ 95。
用法：python3 "lint_t spl.py"
"""
import re, subprocess, sys, os, html as H

ROOT = os.path.dirname(os.path.abspath(__file__))
HTML_PATH = os.path.join(ROOT, '面单生成器.html')
CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'

# 各字体单字符宽度（dot，xmul=1）—— TSC 手册：1=8,2=12,3=16,4=24,5=32
FONT_W = {'TSS24.BF2': 24, 'TSS16.BF2': 16, '1': 12, '2': 16, '3': 16, '4': 24, '5': 48}


def extract_funcs(src, names):
    out = []
    for name in names:
        m = re.search(r'function ' + name + r'\([^)]*\)\s*\{', src)
        if not m:
            print('!! 未找到函数:', name)
            sys.exit(2)
        start = m.start()
        i = src.index('{', start)
        depth, j = 0, i
        while j < len(src):
            if src[j] == '{':
                depth += 1
            elif src[j] == '}':
                depth -= 1
                if depth == 0:
                    break
            j += 1
        out.append(src[start:j + 1])
    return '\n'.join(out)


def build_page(src):
    funcs = extract_funcs(src, ['groupBill', 'wrapChars', 'esc', 'buildNativeTspl'])
    return '''<!DOCTYPE html><html><head><meta charset="UTF-8"></head><body>
<div id="tsplout" style="display:none"></div>
<script>
var F = {
  'f-billcode':'73741667784609','f-sortcode':'101-G6 074','f-route':'广州转','f-date':'2026/12/09',
  'f-sendcode':'8398','f-item':'数码产品',
  'f-sname':'陈*婷子','f-sphone':'13800000004','f-saddr':'示例省份示例市岳麓区桐梓坡西路xx号',
  'f-rname':'王五','f-rphone':'13800000003','f-raddr':'北京市朝阳区示例路2号'
};
function getVal(id){ return F[id]||''; }
function displayVal(k,v,t){ return v; }
''' + funcs + '''
document.getElementById('tsplout').textContent = buildNativeTspl();
</script></body></html>'''


def run_chrome(page_file):
    if not os.path.exists(CHROME):
        print('!! 未找到 Chrome:', CHROME)
        sys.exit(2)
    dom = subprocess.run(
        [CHROME, '--headless', '--disable-gpu', '--no-sandbox',
         '--virtual-time-budget=3000', '--dump-dom', 'file://' + page_file],
        capture_output=True, text=True).stdout
    m = re.search(r'<div id="tsplout"[^>]*>(.*?)</div>', dom, re.S)
    return H.unescape(m.group(1)) if m else ''


def parse_text(l):
    # TEXT x,y,"font",rot,xmul,ymul,"content"
    m = re.match(r'TEXT\s+(-?\d+),(-?\d+),"([^"]+)",(\d+),(\d+),(\d+),"((?:[^"]|"")*)"', l)
    if not m:
        return None
    return dict(x=int(m.group(1)), y=int(m.group(2)), font=m.group(3),
                rot=int(m.group(4)), xmul=int(m.group(5)), ymul=int(m.group(6)),
                content=m.group(7))


def lint(tspl):
    lines = [l for l in tspl.split('\n') if l.strip()]
    nbytes = len(tspl.encode('gbk', errors='replace'))
    checks = []
    score = 0

    # 1 无位图
    has_bitmap = any(l.startswith('BITMAP') for l in lines)
    checks.append(('无位图 BITMAP 指令', not has_bitmap))
    score += 10 if not has_bitmap else 0

    # 2 总字节
    checks.append(('总字节 ≤100KB（实际 %d B = %.1f KB）' % (nbytes, nbytes / 1024.0), nbytes <= 102400))
    score += 10 if nbytes <= 5120 else (8 if nbytes <= 102400 else 0)

    # 3 配对
    ok_pair = (any(l.startswith('SIZE') for l in lines)
               and any(l.startswith('GAP') for l in lines)
               and any(l.strip() == 'CLS' for l in lines)
               and any(l.startswith('PRINT') for l in lines))
    checks.append(('SIZE/GAP/CLS/PRINT 完整配对', ok_pair))
    score += 10 if ok_pair else 0

    # 4 坐标合法
    bad = []
    for l in lines:
        for kind in ('TEXT', 'BARCODE', 'BOX', 'LINE'):
            if l.startswith(kind):
                nums = re.findall(r'-?\d+', l.split('"')[0])
                for n in nums:
                    v = int(n)
                    if v < 0 or v > 1040:
                        bad.append('%s: %s' % (kind, l[:60]))
                break
    checks.append(('所有坐标 ∈ [0,1040]dot', not bad))
    score += 10 if not bad else 0
    if bad:
        checks.append(('  - 越界样本', ' / '.join(bad[:3])))

    # 5 条码数据纯数字 12-16 位
    barcodes = [l for l in lines if l.startswith('BARCODE')]
    ok_bc = all(re.match(r'BARCODE\s+\d+,\d+,"128",\d+,\d+,\d+,\d+,\d+,"\d{12,16}"', l) for l in barcodes)
    checks.append(('条码数据为纯数字12-16位（%d条）' % len(barcodes), ok_bc and len(barcodes) >= 1))
    score += 10 if (ok_bc and barcodes) else 0

    # 6 引号配对（内容无未转义双引号）
    ok_quote = all(l.count('"') % 2 == 0 for l in lines)
    checks.append(('所有指令引号配对正确', ok_quote))
    score += 10 if ok_quote else 0

    # 7 字体白名单：只允许 382W 真机实测通过的字体
    ALLOWED_FONTS = {'1', '2', '3', '4', '5', 'TSS24.BF2'}
    used_fonts = set()
    for l in lines:
        m = re.search(r'"(TSS\d+\.BF2|[0-5])",\d+,\d+,\d+,', l)
        if m:
            used_fonts.add(m.group(1))
    bad_fonts = used_fonts - ALLOWED_FONTS
    ok_zh = not bad_fonts and bool(used_fonts)
    checks.append(('字体白名单（仅实测通过字体，使用 %s）' % ','.join(sorted(used_fonts)), ok_zh))
    score += 10 if ok_zh else 0
    if bad_fonts:
        checks.append(('  - 未验证字体', ','.join(sorted(bad_fonts))))

    # 8 关键元素覆盖
    keymap = {
        '三段码': 'TEXT ' in tspl and ',"4",' in tspl,
        '主条码': any('"128",88,0,0' in l for l in lines),
        '条码数字': ',"3",0,1,1' in tspl and '7374 1667' in tspl,
        '日期': ',"2",0,1,1' in tspl,
        '目的地': 'TSS24.BF2",0,2,2' in tspl,
        '收件人': ',"收"' in tspl or '"收"' in tspl,
        '寄件人': '"寄"' in tspl,
        '寄件码': '寄件码' in tspl,
        '协议条款': '签收即视为' in tspl,
        '签收': '签收人' in tspl,
        '物品描述': '物品描述' in tspl,
        '竖排条码': any(',90,' in l and l.startswith('BARCODE') for l in lines),
    }
    hit = sum(1 for v in keymap.values() if v)
    checks.append(('关键元素覆盖（%d/12）' % hit, hit >= 11))
    score += round(10 * hit / 12.0)

    # 9 单条指令长度
    maxline = max(len(l) for l in lines)
    checks.append(('单条指令 ≤500 字符（最长 %d）' % maxline, maxline <= 500))
    score += 10 if maxline <= 500 else 0

    # 10 文本宽度估算不越界（横向）
    over = []
    for l in lines:
        if not l.startswith('TEXT'):
            continue
        t = parse_text(l)
        if not t or t['rot'] != 0:
            continue
        w = FONT_W.get(t['font'])
        if w is None:
            continue
        width = w * t['xmul'] * len(t['content'])
        if t['x'] + width > 608:
            over.append('%s 超宽(x=%d+%d=%d)' % (t['font'], t['x'], width, t['x'] + width))
    checks.append(('横向文本不越界(≤608dot)', not over))
    score += 10 if not over else 0
    if over:
        checks.append(('  - 超宽样本', ' / '.join(over[:3])))

    return score, nbytes, checks


def main():
    src = open(HTML_PATH, encoding='utf-8').read()
    page = build_page(src)
    pf = '/tmp/lint_page.html'
    open(pf, 'w', encoding='utf-8').write(page)
    tspl = run_chrome(pf)
    if not tspl:
        print('!! 生成 TSPL 失败（JS 可能报错）')
        sys.exit(2)
    score, nbytes, checks = lint(tspl)

    print('=== 面单 TSPL lint ===')
    print('指令总字节：%d B（%.2f KB），指令条数：%d' % (nbytes, nbytes / 1024.0, len(tspl.split('\n'))))
    print('-' * 52)
    for name, ok in checks:
        mark = 'PASS' if ok else 'FAIL'
        print('[%s] %s' % (mark, name))
    print('-' * 52)
    passed = score >= 95
    print('总分：%d / 100  →  %s' % (score, 'PASS（≥95）' if passed else 'FAIL（<95，需继续优化）'))
    print()
    print('--- 生成的 TSPL 前 20 行 ---')
    for l in tspl.split('\n')[:20]:
        print('  ' + l[:110])
    sys.exit(0 if passed else 1)


if __name__ == '__main__':
    main()
