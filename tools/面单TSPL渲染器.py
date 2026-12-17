#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
面单 TSPL 打印指令 → 可视化渲染器（自检工具）
用法：python3 面单TSPL渲染器.py [输出png路径]
产出：把 buildNativeTspl() 生成的 TSPL 指令逐条解析，渲染成 608×1040 的 PNG，
     用于「打印前先看图」核对布局（是否重叠/越界/缺元素），避免浪费打印纸。
依赖：Google Chrome（headless）+ JsBarcode.all.min.js（同目录）
"""
import re, subprocess, json, html as H, os, sys

ROOT = os.path.dirname(os.path.abspath(__file__))
HTML_PATH = os.path.join(ROOT, '面单生成器.html')
CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
JSBARCODE = os.path.join(ROOT, 'JsBarcode.all.min.js')
# 快递支持：--courier all|zhongtong，输出 _面单素材/<快递>渲染.png
import argparse
_ap = argparse.ArgumentParser(add_help=False)
_ap.add_argument('--courier', default='zhongtong')
_ap.add_argument('out', nargs='?', default=None)
_args, _ = _ap.parse_known_args()
COURIER = _args.courier
COURIERS = ['zhongtong']
OUT = _args.out or os.path.join(ROOT, '面单TSPL渲染.png')

# TSPL 点阵字体尺寸（宽, 高, 单位 dot）—— TSC 手册权威值
# 内置字体：1=8×12, 2=12×20, 3=16×24, 4=24×32, 5=32×48（0 为可变 TrueType，代码不使用）
FONT = {'1': (12, 20), '2': (16, 24), '3': (16, 24),
        '4': (24, 32), '5': (48, 64), 'TSS24.BF2': (24, 24)}

MOCK = {
    'f-billcode': '73741667784609', 'f-sortcode': '101-G6 074', 'f-route': '广州转',
    'f-date': '2026/12/09', 'f-sendcode': '8398', 'f-item': '数码产品',
    'f-sname': '陈*婷子', 'f-sphone': '13800000004', 'f-saddr': '示例省份示例市岳麓区桐梓坡西路xx号',
    'f-rname': '王五', 'f-rphone': '13800000003', 'f-raddr': '北京市朝阳区示例路2号'
}


def extract_funcs(src, names):
    out = []
    for name in names:
        m = re.search(r'function ' + name + r'\([^)]*\)\s*\{', src)
        st = m.start(); i = src.index('{', st); d = 0; j = i
        while j < len(src):
            if src[j] == '{':
                d += 1
            elif src[j] == '}':
                d -= 1
                if d == 0:
                    break
            j += 1
        out.append(src[st:j + 1])
    return '\n'.join(out)


def gen_tspl(src):
    funcs = extract_funcs(src, ['groupBill', 'wrapChars', 'esc', 'buildNativeTspl'])
    mock_js = json.dumps(MOCK, ensure_ascii=False)
    page = '''<!DOCTYPE html><html><head><meta charset="UTF-8"></head><body><div id="o"></div><script>
var F = ''' + mock_js + ''';
function getVal(id){ return F[id]||''; }
function displayVal(k,v,t){ return v; }
''' + funcs + '''
document.getElementById('o').textContent = buildNativeTspl();
</script></body></html>'''
    pf = '/tmp/_tsp_gen.html'
    open(pf, 'w', encoding='utf-8').write(page)
    dom = subprocess.run([CHROME, '--headless', '--disable-gpu', '--no-sandbox',
                          '--virtual-time-budget=3000', '--dump-dom', 'file://' + pf],
                         capture_output=True, text=True).stdout
    m = re.search(r'<div id="o"[^>]*>(.*?)</div>', dom, re.S)
    return H.unescape(m.group(1)) if m else ''


RENDER_JS = r'''
const FONT={'1':[8,12],'2':[12,20],'3':[16,24],'4':[24,32],'5':[32,48],'TSS24.BF2':[24,24]};
const cv=document.getElementById('c');cv.width=608;cv.height=1040;
const ctx=cv.getContext('2d');ctx.fillStyle='#fff';ctx.fillRect(0,0,608,1040);ctx.fillStyle='#000';ctx.strokeStyle='#000';
let bc=[];
function box(l){const m=l.match(/^BOX\s+(-?\d+),(-?\d+),(-?\d+),(-?\d+),(-?\d+)/);if(!m)return;ctx.lineWidth=+m[5];ctx.strokeRect(+m[1],+m[2],+m[3]-+m[1],+m[4]-+m[2]);}
function line(l){const m=l.match(/^LINE\s+(-?\d+),(-?\d+),(-?\d+),(-?\d+),(-?\d+)/);if(!m)return;ctx.lineWidth=+m[5];ctx.beginPath();ctx.moveTo(+m[1],+m[2]);ctx.lineTo(+m[3],+m[4]);ctx.stroke();}
function text(l){const m=l.match(/^TEXT\s+(-?\d+),(-?\d+),"([^"]+)",(-?\d+),(-?\d+),(-?\d+),"((?:[^"]|"")*)"/);if(!m)return;const x=+m[1],y=+m[2],font=m[3],rot=+m[4],xmul=+m[5],ymul=+m[6],c=m[7];const f=FONT[font];if(!f)return;const ch=f[1]*ymul;ctx.fillStyle='#000';const cw=chr=>{let w=f[0];if(font.indexOf('TSS')===0&&/[\x00-\x7F]/.test(chr))w=f[1]/2;return w*xmul;};ctx.textBaseline='top';ctx.textAlign='left';if(rot===0){ctx.font=Math.round(ch*0.9)+'px "PingFang SC","Microsoft YaHei","SimHei",monospace,sans-serif';let px=x;for(let i=0;i<c.length;i++){ctx.fillText(c[i],px,y);px+=cw(c[i]);}}else{ctx.save();ctx.translate(x,y);ctx.rotate(rot*Math.PI/180);ctx.font=Math.round(ch*0.9)+'px monospace';let px=0;for(let i=0;i<c.length;i++){ctx.fillText(c[i],px,0);px+=cw(c[i]);}ctx.restore();}}
function barcode(l){const m=l.match(/^BARCODE\s+(-?\d+),(-?\d+),"128",(-?\d+),(-?\d+),(-?\d+),(-?\d+),(-?\d+),"(\d+)"/);if(!m)return;const x=+m[1],y=+m[2],h=+m[3],rot=+m[5],narrow=+m[6],d=m[8];const t=document.createElement('canvas');JsBarcode(t,d,{format:'CODE128',width:narrow,height:h,displayValue:false,margin:0});if(rot===0)ctx.drawImage(t,x,y,t.width,h);else if(rot===90){ctx.save();ctx.translate(x,y);ctx.rotate(Math.PI/2);ctx.drawImage(t,0,0,t.width,h);ctx.restore();}}
for(const raw of TSPL.split('\n')){const l=raw.trim();if(!l)continue;if(/^(SIZE|GAP|PRINT)/.test(l)||l==='CLS')continue;if(l.startsWith('BOX'))box(l);else if(l.startsWith('LINE'))line(l);else if(l.startsWith('TEXT'))text(l);else if(l.startsWith('BARCODE'))bc.push(l);}
for(const b of bc)barcode(b);document.title='RENDERED';
'''


def render_png(tspl, out):
    rh = '''<!DOCTYPE html><html><head><meta charset="UTF-8">
<script src="file://''' + JSBARCODE + '''"></script>
<style>body{background:#888;margin:0;padding:20px}canvas{background:#fff;width:1216px;height:2080px}</style>
</head><body><canvas id="c"></canvas>
<script>var TSPL=''' + json.dumps(tspl, ensure_ascii=False) + ''';
''' + RENDER_JS + '''
</script></body></html>'''
    pf = '/tmp/_tsp_render.html'
    open(pf, 'w', encoding='utf-8').write(rh)
    subprocess.run([CHROME, '--headless', '--disable-gpu', '--no-sandbox',
                    '--run-all-compositor-stages-before-draw', '--virtual-time-budget=3000',
                    '--screenshot=' + out, '--window-size=1260,2140', 'file://' + pf],
                   capture_output=True)
    return os.path.getsize(out) if os.path.exists(out) else 0


if __name__ == '__main__':
    src = open(HTML_PATH, encoding='utf-8').read()
    sys.path.insert(0, os.path.join(ROOT, 'verify'))
    from tspl_base import gen_tspl as gen_tspl_multi
    targets = COURIERS if COURIER == 'all' else [COURIER]
    outdir = os.path.join(ROOT, '_面单素材')
    os.makedirs(outdir, exist_ok=True)
    for c in targets:
        tspl = gen_tspl_multi(src, c, tag='render_' + c)
        if not tspl:
            print('!! %s 生成 TSPL 失败' % c)
            sys.exit(2)
        out = os.path.join(outdir, c + '渲染.png') if COURIER == 'all' else OUT
        size = render_png(tspl, out)
        print('%s: TSPL %d 行 %d 字节 -> %s (%d bytes)'
              % (c, len(tspl.split(chr(10))), len(tspl.encode('gbk')), out, size))
