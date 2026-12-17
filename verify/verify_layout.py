#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""布局重叠门禁：把 TSPL 的 TEXT/BARCODE 还原成点阵包围盒，检测元素相互重叠与越界。
lint 只查指令合法性，不查排版；本脚本专查「随便排版」。
用法：python3 verify_layout.py --courier all|zhongtong
"""
import sys, re, argparse, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tspl_base import HTML_PATH, gen_tspl

# (单字宽, 字高) dot，xmul/ymul=1 —— TSC 手册：1=8×12,2=12×20,3=16×24,4=24×32,5=32×48
FONT = {'TSS24.BF2': (24, 24), 'TSS16.BF2': (16, 16),
        '1': (12, 20), '2': (16, 24), '3': (16, 24), '4': (24, 32), '5': (48, 64)}
COURIERS = ['zhongtong']


def boxes_from_tspl(tspl):
    out = []
    for raw in tspl.split('\n'):
        l = raw.strip()
        if l.startswith('TEXT'):
            m = re.match(r'TEXT\s+(-?\d+),(-?\d+),"([^"]+)",(\d+),(\d+),(\d+),"((?:[^"]|"")*)"', l)
            if not m:
                continue
            x, y, font, rot, xm, ym, content = (int(m.group(1)), int(m.group(2)), m.group(3),
                                                 int(m.group(4)), int(m.group(5)), int(m.group(6)), m.group(7))
            f = FONT.get(font)
            if not f or rot != 0:
                continue  # 竖排文字单独跳过，横向检测为主
            w = f[0] * xm * len(content)
            h = f[1] * ym
            out.append(('TEXT:' + content[:12], x, y - h, x + w, y))
        elif l.startswith('BARCODE'):
            m = re.match(r'BARCODE\s+(-?\d+),(-?\d+),"128",(\d+),(\d+),(\d+),(\d+),(\d+),"([^"]+)"', l)
            if not m:
                continue
            x, y, h, rot, narrow, wide, data = (int(m.group(1)), int(m.group(2)), int(m.group(3)),
                                                 int(m.group(5)), int(m.group(6)), int(m.group(7)), m.group(8))
            # Code128 每字符约 12dot（narrow=3 实测），旋转后宽高互换
            bw = len(data) * 12
            if rot == 90:
                out.append(('BARCODE-V', x, y, x + h, y + bw))
            else:
                out.append(('BARCODE-H', x, y, x + bw, y + h))
    return out


def overlap(a, b):
    _, ax1, ay1, ax2, ay2 = a
    _, bx1, by1, bx2, by2 = b
    ix = min(ax2, bx2) - max(ax1, bx1)
    iy = min(ay2, by2) - max(ay1, by1)
    return ix > 4 and iy > 4  # 容差 4dot，避免相邻文字误报


def lines_from_tspl(tspl):
    """取横向分隔线：LINE x1,y,x2,y,w —— 只收水平线。"""
    out = []
    for l in tspl.split('\n'):
        m = re.match(r'LINE\s+(-?\d+),(-?\d+),(-?\d+),(-?\d+),(\d+)', l.strip())
        if m:
            x1, y1, x2, y2 = int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4))
            if y1 == y2:
                out.append((x1, x2, y1))
    return out


def check(tspl):
    boxes = boxes_from_tspl(tspl)
    issues = []
    # 越界（外框内 12..596 x, 12..1028 y）
    for b in boxes:
        name, x1, y1, x2, y2 = b
        if x1 < 8 or x2 > 600 or y1 < 8 or y2 > 1032:
            issues.append('越界 %s (x%d-%d,y%d-%d)' % (name, x1, x2, y1, y2))
    # 相互重叠
    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            if overlap(boxes[i], boxes[j]):
                issues.append('重叠 %s × %s' % (boxes[i][0], boxes[j][0]))
    # 文字压横线（文字包围盒与水平线 y 相交且 x 有交集）
    for name, bx1, by1, bx2, by2 in boxes:
        if not name.startswith('TEXT'):
            continue
        for lx1, lx2, ly in lines_from_tspl(tspl):
            if by1 + 3 < ly < by2 - 3 and bx1 < lx2 - 4 and bx2 > lx1 + 4:
                issues.append('文字压线 %s @y=%d' % (name, ly))
                break
    return issues, len(boxes)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--courier', default='all', choices=['all'] + COURIERS)
    args = ap.parse_args()
    src = open(HTML_PATH, encoding='utf-8').read()
    targets = COURIERS if args.courier == 'all' else [args.courier]
    all_ok = True
    print('=== 布局重叠门禁（代码判定，非目视）===')
    for c in targets:
        tspl = gen_tspl(src, c, tag='layout_' + c)
        issues, n = check(tspl)
        ok = not issues
        all_ok = all_ok and ok
        print('[%s] %s ｜ %d 个元素 ｜ %d 处问题' % (c, 'PASS' if ok else 'FAIL', n, len(issues)))
        for x in issues[:15]:
            print('    - ' + x)
        if len(issues) > 15:
            print('    ... 另有 %d 处' % (len(issues) - 15))
    print('总结果: %s' % ('PASS' if all_ok else 'FAIL'))
    sys.exit(0 if all_ok else 1)


if __name__ == '__main__':
    main()
