#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""多快递 TSPL lint 门禁。
硬门禁：① 禁止 BITMAP；② 单次指令 ≤100KB（超即 FAIL，不看分数）。
通过线：总分 ≥95。
用法：python3 lint_multi.py --courier all|zhongtong
"""
import sys, re, argparse, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tspl_base import ROOT, HTML_PATH, gen_tspl, MOCK

FONT_W = {'TSS24.BF2': 24, 'TSS16.BF2': 16, '0': 8, '1': 12, '2': 16, '3': 16, '4': 24, '5': 48}
ALLOWED_FONTS = {'0', '1', '2', '3', '4', '5', 'TSS24.BF2'}
COURIERS = ['zhongtong']


def parse_text(l):
    m = re.match(r'TEXT\s+(-?\d+),(-?\d+),"([^"]+)",(\d+),(\d+),(\d+),"((?:[^"]|"")*)"', l)
    if not m:
        return None
    return dict(x=int(m.group(1)), y=int(m.group(2)), font=m.group(3),
                rot=int(m.group(4)), xmul=int(m.group(5)), ymul=int(m.group(6)),
                content=m.group(7))


def lint(tspl, courier):
    lines = [l for l in tspl.split('\n') if l.strip()]
    nbytes = len(tspl.encode('gbk', errors='replace'))
    checks = []
    score = 0

    # 1 无位图（硬门禁）
    has_bitmap = any(l.startswith('BITMAP') for l in lines)
    checks.append(('无位图 BITMAP 指令', not has_bitmap))
    score += 10 if not has_bitmap else 0

    # 2 ≤100KB（硬门禁）
    checks.append(('总字节 ≤100KB（实际 %d B = %.2f KB）' % (nbytes, nbytes / 1024.0), nbytes <= 102400))
    score += 10 if nbytes <= 5120 else (8 if nbytes <= 102400 else 0)

    # 3 配对
    ok_pair = (any(l.startswith('SIZE') for l in lines) and any(l.startswith('GAP') for l in lines)
               and any(l.strip() == 'CLS' for l in lines) and any(l.startswith('PRINT') for l in lines))
    checks.append(('SIZE/GAP/CLS/PRINT 完整配对', ok_pair))
    score += 10 if ok_pair else 0

    # 4 坐标合法
    bad = []
    for l in lines:
        for kind in ('TEXT', 'BARCODE', 'BOX', 'LINE'):
            if l.startswith(kind):
                for n in re.findall(r'-?\d+', l.split('"')[0]):
                    if int(n) < 0 or int(n) > 1040:
                        bad.append(kind + ': ' + l[:60])
                break
    checks.append(('所有坐标 ∈ [0,1040]dot', not bad))
    score += 10 if not bad else 0

    # 5 条码数据合法（数字或字母数字，Code128 支持）
    barcodes = [l for l in lines if l.startswith('BARCODE')]
    ok_bc = all(re.match(r'BARCODE\s+\d+,\d+,"128",\d+,\d+,\d+,\d+,\d+,"[A-Za-z0-9]{8,20}"', l) for l in barcodes)
    checks.append(('条码数据为字母数字8-20位（%d条）' % len(barcodes), ok_bc and len(barcodes) >= 1))
    score += 10 if (ok_bc and barcodes) else 0

    # 6 引号配对
    ok_quote = all(l.count('"') % 2 == 0 for l in lines)
    checks.append(('所有指令引号配对正确', ok_quote))
    score += 10 if ok_quote else 0

    # 7 字体白名单
    used_fonts = set()
    for l in lines:
        m = re.search(r'"(TSS\d+\.BF2|[0-5])",\d+,\d+,\d+,', l)
        if m:
            used_fonts.add(m.group(1))
    bad_fonts = used_fonts - ALLOWED_FONTS
    checks.append(('字体白名单（使用 %s）' % ','.join(sorted(used_fonts)), not bad_fonts and bool(used_fonts)))
    score += 10 if (not bad_fonts and used_fonts) else 0

    # 8 关键元素覆盖：各家检查自己的标识字段
    if courier == 'zhongtong':
        keymap = {
            '三段码': ',"4",' in tspl, '主条码': any('"128",88,0,0' in l for l in lines),
            '条码数字': ',"3",0,1,1' in tspl, '日期': ',"2",0,1,1' in tspl,
            '目的地': 'TSS24.BF2",0,2,2' in tspl, '收件人': '"收"' in tspl, '寄件人': '"寄"' in tspl,
            '寄件码': '寄件码' in tspl, '协议条款': '签收即视为' in tspl, '签收': '签收人' in tspl,
            '物品描述': '物品描述' in tspl, '竖排条码': any(',90,' in l and l.startswith('BARCODE') for l in lines),
        }
    else:
        # 表驱动模板：按 OCR 字段值是否落入指令判断（用 MOCK 里的唯一值做锚点）
        anchors = {
            '运单号条码': MOCK['f-billcode'],
            '分拣码': MOCK['f-sortcode'],
            '目的地': MOCK['f-route'],
            '收件人': MOCK['f-rname'],
            '寄件人': MOCK['f-sname'],
        }
        keymap = {k: (v in tspl) for k, v in anchors.items()}
        keymap['主条码'] = any(l.startswith('BARCODE') for l in lines)
        keymap['竖排条码'] = any(',90,' in l and l.startswith('BARCODE') for l in lines)
    hit = sum(1 for v in keymap.values() if v)
    checks.append(('关键元素覆盖（%d/%d）' % (hit, len(keymap)), hit >= len(keymap)))
    score += round(10 * hit / len(keymap))

    # 9 单条长度
    maxline = max(len(l) for l in lines)
    checks.append(('单条指令 ≤500 字符（最长 %d）' % maxline, maxline <= 500))
    score += 10 if maxline <= 500 else 0

    # 10 横向不越界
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
        if t['x'] + w * t['xmul'] * len(t['content']) > 608:
            over.append('%s 超宽(x=%d)' % (t['font'], t['x']))
    checks.append(('横向文本不越界(≤608dot)', not over))
    score += 10 if not over else 0

    return score, nbytes, checks, has_bitmap


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--courier', default='all', choices=['all'] + COURIERS)
    args = ap.parse_args()
    src = open(HTML_PATH, encoding='utf-8').read()
    targets = COURIERS if args.courier == 'all' else [args.courier]
    all_pass = True
    print('=== 多快递 TSPL lint ===')
    for c in targets:
        tspl = gen_tspl(src, c, tag='lint_' + c)
        if not tspl:
            print('[%s] FAIL: TSPL 生成失败' % c)
            all_pass = False
            continue
        score, nbytes, checks, has_bitmap = lint(tspl, c)
        hard_fail = has_bitmap or nbytes > 102400
        passed = score >= 95 and not hard_fail
        all_pass = all_pass and passed
        print('-' * 56)
        print('快递: %s ｜ %d 行 ｜ %d B (%.2f KB) ｜ 总分 % d/100'
              % (c, len(tspl.split('\n')), nbytes, nbytes / 1024.0, score))
        for name, ok in checks:
            print('  [%s] %s' % ('PASS' if ok else 'FAIL', name))
        print('  => %s%s' % ('PASS' if passed else 'FAIL',
                             '（硬门禁失败：位图或超100KB）' if hard_fail else ''))
    print('-' * 56)
    print('总结果: %s' % ('PASS' if all_pass else 'FAIL'))
    sys.exit(0 if all_pass else 1)


if __name__ == '__main__':
    main()
