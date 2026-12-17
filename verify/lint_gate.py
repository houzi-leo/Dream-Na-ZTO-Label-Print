#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
面单 TSPL 打印门禁（唯一放行口）—— lint_gate.py

为什么旧 lint 会「95 分通过但打印仍有差异」：
  旧 lint 只查「指令格式自洽」，不查「与真机是否一致」。评分分母里没有「真机一致度」。
  本门禁补上缺失的两环：
    ① 字体表一致性：六处代码常量必须与 TSC 手册权威值对齐（旧代码 font1/2/3/4/5 四处打架）。
    ② 校准坐实拦截：读 打印校准表.json，凡 status != verified 且被当前 TSPL 用到的项，
       conflict 一律 FAIL；assumed 高影响项 FAIL（禁止下一步），低影响项 WARN（降分）。

放行规则（后续任何修改必须先全绿才能下一步）：
  - 硬门禁（位图 / 超 100KB）→ FAIL
  - 字体表不一致（conflict）→ FAIL
  - 校准表 assumed 高影响项被用到 → FAIL
  - 以上全过，且总分 ≥ 95 → PASS

用法：python3 lint_gate.py [--courier all|zhongtong] [--allow-assumed]
"""
import re, sys, os, json, argparse

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, 'verify'))
from tspl_base import HTML_PATH, gen_tspl, MOCK

CALIB = os.path.join(ROOT, '打印校准表.json')
COURIERS = ['zhongtong']

# ===== 权威字体表（TSC 手册，单一事实源）：key -> (宽, 高) dot =====
AUTH_FONT = {'0': (8, 12), '1': (12, 20), '2': (16, 24), '3': (16, 24),
             '4': (24, 32), '5': (48, 64), 'TSS24.BF2': (24, 24), 'TSS16.BF2': (16, 16)}

# 校准项拦截级别：block=True 的 assumed 项被用到即 FAIL；False 只 WARN
CALIB_RULE = {
    'font_size_table':        {'block': True,  'kind': 'conflict'},
    'rotation90_direction':   {'block': True,  'kind': 'assumed'},
    'tss24_ascii_halfwidth':  {'block': True,  'kind': 'assumed'},
    'printer_margin_offset':  {'block': True,  'kind': 'assumed'},
    'barcode_narrow_wide':    {'block': True,  'kind': 'assumed'},
    'gap_label':              {'block': False, 'kind': 'assumed'},
    'barcode_char_width':     {'block': False, 'kind': 'assumed'},
    'ocr_field_variability':  {'block': False, 'kind': 'assumed'},
    'text_y_anchor':          {'block': False, 'kind': 'verified'},
}


def parse_text(l):
    m = re.match(r'TEXT\s+(-?\d+),(-?\d+),"([^"]+)",(\d+),(\d+),(\d+),"((?:[^"]|"")*)"', l)
    if not m:
        return None
    return dict(x=int(m.group(1)), y=int(m.group(2)), font=m.group(3), rot=int(m.group(4)),
                xmul=int(m.group(5)), ymul=int(m.group(6)), content=m.group(7))


def parse_barcode(l):
    m = re.match(r'BARCODE\s+(-?\d+),(-?\d+),"128",(\d+),(\d+),(\d+),(\d+),(\d+),"([^"]+)"', l)
    if not m:
        return None
    return dict(x=int(m.group(1)), y=int(m.group(2)), h=int(m.group(3)), rot=int(m.group(5)),
                narrow=int(m.group(6)), data=m.group(8))


# ---------- 检查 1：字体表一致性（扫描六处定义 vs 权威值） ----------
def font_scan():
    """返回 [(位置, font, 声明宽, 权威宽, 是否一致)] 的差异清单。"""
    files = {
        '面单生成器.html:1011 FONT_W_JS': (os.path.join(ROOT, '面单生成器.html'),
                                     r'var FONT_W_JS\s*=\s*\{(.*?)\}'),
        '面单生成器.html:1240 FONT_DOTS': (os.path.join(ROOT, '面单生成器.html'),
                                     r'var FONT_DOTS\s*=\s*\{(.*?)\}'),
        'lint_t spl.py:17 FONT_W':       (os.path.join(ROOT, 'lint_t spl.py'),
                                     r'FONT_W\s*=\s*\{(.*?)\}'),
        'verify/lint_multi.py:12 FONT_W': (os.path.join(ROOT, 'verify/lint_multi.py'),
                                     r'FONT_W\s*=\s*\{(.*?)\}'),
        'verify/verify_layout.py FONT':  (os.path.join(ROOT, 'verify/verify_layout.py'),
                                     r'FONT\s*=\s*\{(.*?)\}'),
        '面单TSPL渲染器.py FONT':         (os.path.join(ROOT, '面单TSPL渲染器.py'),
                                     r'FONT\s*=\s*\{(.*?)\}'),
    }
    diffs = []
    for label, (path, pat) in files.items():
        if not os.path.exists(path):
            diffs.append((label, 'FILE-MISSING', '-', '-', True))
            continue
        src = open(path, encoding='utf-8').read()
        m = re.search(pat, src, re.S)
        if not m:
            continue
        body = m.group(1)
        for font in ['0', '1', '2', '3', '4', '5']:
            fm = re.search(r"['\"]" + font + r"['\"]\s*:\s*(\[[^\]]*\]|\([^)]*\)|\d+)", body)
            if not fm:
                continue
            val = fm.group(1)
            if val.startswith('[') or val.startswith('('):
                w = int(re.search(r'\d+', val).group())
            else:
                w = int(val)
            aw = AUTH_FONT[font][0]
            if w != aw:
                diffs.append((label, font, w, aw, True))
    return diffs


# ---------- 检查 2：校准坐实拦截 ----------
def detect_calib_usage(tspl):
    """判断每个校准项是否被当前 TSPL 用到。返回 {key: 是否用到}。"""
    lines = [l for l in tspl.split('\n') if l.strip()]
    has_barcode = any(l.startswith('BARCODE') for l in lines)
    has_rot90 = any(re.search(r',90,', l) for l in lines if l.startswith(('BARCODE', 'TEXT')))
    has_gap = any(l.startswith('GAP') for l in lines)
    tss_ascii = any(('TSS24.BF2' in l) and re.search(r'[0-9A-Za-z]', l.split('"')[-2] if '"' in l else '')
                    for l in lines if l.startswith('TEXT'))
    fonts_used = set()
    for l in lines:
        t = parse_text(l)
        if t:
            fonts_used.add(t['font'])
    uses_small_font = bool(fonts_used & {'1', '2', '3', '4', '5'})
    return {
        'font_size_table': uses_small_font,
        'rotation90_direction': has_rot90,
        'tss24_ascii_halfwidth': tss_ascii,
        'printer_margin_offset': True,          # 任何实际打印都受机械偏移影响
        'barcode_narrow_wide': has_barcode,
        'gap_label': has_gap,
        'barcode_char_width': has_barcode,
        'ocr_field_variability': True,          # 字段值可变，恒需覆盖边界
        'text_y_anchor': any(l.startswith('TEXT') for l in lines),
    }


def calib_check(tspl):
    data = json.load(open(CALIB, encoding='utf-8'))
    params = {p['key']: p for p in data['params']}
    usage = detect_calib_usage(tspl)
    fail, warn, ok = [], [], []
    for key, rule in CALIB_RULE.items():
        if not usage.get(key):
            continue
        p = params[key]
        if p['status'] == 'verified':
            ok.append(key)
        elif p['status'] == 'conflict':
            fail.append((key, p['name'], '冲突：' + p['current'][:60]))
        elif rule['block']:
            fail.append((key, p['name'], '未坐实(assumed)：' + p['impact']))
        else:
            warn.append((key, p['name'], p['impact']))
    return fail, warn, ok


# ---------- 检查 3：语法合法性（用权威字体表） ----------
def syntax_check(tspl):
    lines = [l for l in tspl.split('\n') if l.strip()]
    nbytes = len(tspl.encode('gbk', errors='replace'))
    checks, oks = [], []
    has_bitmap = any(l.startswith('BITMAP') for l in lines)
    oks.append(not has_bitmap)
    checks.append(('无位图 BITMAP', not has_bitmap))
    oks.append(nbytes <= 102400)
    checks.append(('总字节≤100KB(%.2fKB)' % (nbytes / 1024.0), nbytes <= 102400))
    ok_pair = (any(l.startswith('SIZE') for l in lines) and any(l.startswith('GAP') for l in lines)
               and any(l.strip() == 'CLS' for l in lines) and any(l.startswith('PRINT') for l in lines))
    oks.append(ok_pair)
    checks.append(('SIZE/GAP/CLS/PRINT 配对', ok_pair))
    bad_coord = [l[:50] for l in lines if l[:4] in ('TEXT', 'BARC', 'BOX ', 'LINE')
                 and any(int(n) < 0 or int(n) > 1040 for n in re.findall(r'-?\d+', l.split('"')[0]))]
    oks.append(not bad_coord)
    checks.append(('坐标∈[0,1040]dot', not bad_coord))
    bc = [parse_barcode(l) for l in lines if l.startswith('BARCODE')]
    ok_bc = bool(bc) and all(b and re.match(r'^\d{12,16}$', b['data']) for b in bc)
    oks.append(ok_bc)
    checks.append(('条码数据纯数字12-16位(%d条)' % len(bc), ok_bc))
    ok_quote = all(l.count('"') % 2 == 0 for l in lines)
    oks.append(ok_quote)
    checks.append(('引号配对', ok_quote))
    score = round(40 * sum(oks) / 6)
    return score, checks, has_bitmap, nbytes, lines


# ---------- 检查 4：布局重叠/越界（用权威字体表） ----------
def layout_check(lines):
    boxes, issues = [], []
    for l in lines:
        if l.startswith('TEXT'):
            t = parse_text(l)
            if not t or t['rot'] != 0:
                continue
            f = AUTH_FONT.get(t['font'])
            if not f:
                continue
            w = f[0] * t['xmul'] * len(t['content'])
            h = f[1] * t['ymul']
            boxes.append(('TEXT:' + t['content'][:10], t['x'], t['y'], t['x'] + w, t['y'] + h))
        elif l.startswith('BARCODE'):
            b = parse_barcode(l)
            if not b:
                continue
            bw = len(b['data']) * 12
            if b['rot'] == 90:
                boxes.append(('BC-V', b['x'], b['y'], b['x'] + b['h'], b['y'] + bw))
            else:
                boxes.append(('BC-H', b['x'], b['y'], b['x'] + bw, b['y'] + b['h']))
    for name, x1, y1, x2, y2 in boxes:
        if x1 < 8 or x2 > 600 or y1 < 8 or y2 > 1032:
            issues.append('越界 %s(x%d-%d,y%d-%d)' % (name, x1, x2, y1, y2))
    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            a, b = boxes[i], boxes[j]
            ix = min(a[3], b[3]) - max(a[1], b[1])
            iy = min(a[4], b[4]) - max(a[2], b[2])
            if ix > 4 and iy > 4:
                issues.append('重叠 %s × %s' % (a[0], b[0]))
    return issues, len(boxes)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--courier', default='all', choices=['all'] + COURIERS)
    ap.add_argument('--allow-assumed', action='store_true', help='接受未坐实假设（仅降级不拦死）')
    args = ap.parse_args()

    src = open(HTML_PATH, encoding='utf-8').read()

    # A. 字体表一致性（全局，与具体快递无关）
    diffs = font_scan()
    font_ok = not diffs
    font_score = 15 if font_ok else 0

    targets = COURIERS if args.courier == 'all' else [args.courier]
    all_pass = True

    print('=' * 60)
    print('面单 TSPL 打印门禁 lint_gate（唯一放行口）')
    print('=' * 60)

    # A 字体一致性
    print('[A] 字体表一致性（六处定义 vs TSC 手册权威值）')
    if font_ok:
        print('    PASS：全部字体宽度与权威值一致')
    else:
        print('    FAIL：发现 %d 处不一致' % len(diffs))
        for label, font, w, aw, _ in diffs:
            print('        ✗ %s: font"%s" 声明宽=%s，权威宽=%s' % (label, font, w, aw))
        all_pass = False
    print()

    # B/C/D 逐快递
    for c in targets:
        tspl = gen_tspl(src, c, tag='gate_' + c)
        if not tspl:
            print('[%s] FAIL：TSPL 生成失败（JS 报错）' % c)
            all_pass = False
            continue
        syn_score, checks, has_bitmap, nbytes, lines = syntax_check(tspl)
        lay_issues, nbox = layout_check(lines)
        lay_ok = not lay_issues
        lay_score = 30 if lay_ok else 0
        cfail, cwarn, cok = calib_check(tspl)
        calib_score = round(15 * len(cok) / max(1, len(CALIB_RULE)))

        print('-' * 60)
        print('[%s] %d 行 / %d B(%.2fKB) / %d 元素' % (c, len(lines), nbytes, nbytes / 1024.0, nbox))
        for name, ok in checks:
            print('    [%s] %s' % ('PASS' if ok else 'FAIL', name))
        print('    [%s] 布局无重叠/越界' % ('PASS' if lay_ok else 'FAIL'))
        for x in lay_issues[:10]:
            print('        ✗ ' + x)

        print('    -- 校准坐实检查 --')
        for key, name, why in cfail:
            print('    [FAIL] 未坐实拦截：%s —— %s' % (name, why))
        for key, name, why in cwarn:
            print('    [WARN] 未坐实(低影响)：%s —— %s' % (name, why))
        print('    已坐实：%d/%d' % (len(cok), len(CALIB_RULE)))

        score = syn_score + lay_score + font_score + calib_score
        hard = has_bitmap or nbytes > 102400
        calib_block = bool(cfail) and not args.allow_assumed
        passed = (not hard) and font_ok and (not calib_block) and score >= 95
        all_pass = all_pass and passed
        verdict = 'PASS' if passed else ('PASS*（--allow-assumed，接受风险）'
                                         if args.allow_assumed and not hard and font_ok and score >= 95 else 'FAIL')
        print('    => %s ｜ 总分 %d/100（语法%d + 布局%d + 字体%d + 校准%d）'
              % (verdict, score, syn_score, lay_score, font_score, calib_score))

    print('=' * 60)
    print('总结果: %s' % ('PASS' if all_pass else 'FAIL'))
    if not all_pass:
        print('下一步被门禁拦截：先坐实校准表里标 assumed/conflict 的项，或修复字体表冲突，再重跑。')
        print('只有全绿才能进入「真机打印」或「下一步修改」。')
    sys.exit(0 if all_pass else 1)


if __name__ == '__main__':
    main()
