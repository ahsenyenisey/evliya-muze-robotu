#!/usr/bin/env python3
"""rapor.md dosyasından teslim edilecek PDF'i üretir (Mac + Google Chrome).

Çalıştırma (depo kökünde):  python3 docs/rapor/pdf_uret.py
"""
import html, os, re, subprocess, tempfile
BURASI = os.path.dirname(os.path.abspath(__file__))
PDF = os.path.join(BURASI, '1306230123_1306220177_1306230081.pdf')
CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
KAPAK = '''<section class="kapak"><p class="ders">BIMU4101 – Introduction to Mobile Robotics<br>Final Projesi</p>
<h1>EVLİYA</h1><p class="alt">Müze Gece Devriyesi Robotu</p>
<p class="alt2">Haritalama, konum bulma ve otonom navigasyon</p>
<table><tr><th>Grup üyesi</th><th>Öğrenci numarası</th></tr>
<tr><td>Ahsen Yenisey</td><td>1306230123</td></tr><tr><td>İsa Şebib</td><td>1306220177</td></tr>
<tr><td>Hüseyin Atay</td><td>1306230081</td></tr></table>
<p><b>GitHub deposu</b><br><a href="https://github.com/ahsenyenisey/evliya-muze-robotu">https://github.com/ahsenyenisey/evliya-muze-robotu</a></p>
<p class="tarih">27 Aralık 2026</p></section>'''
CSS = '''@page{size:A4;margin:17mm 17mm 16mm}@page yatay{size:A4 landscape;margin:10mm}
body{font:10.3pt/1.45 "Helvetica Neue",Arial,sans-serif;color:#1c2430;margin:0}
h2{font-size:16pt;color:#1d3557;border-bottom:2px solid #c9a227;padding-bottom:3px;margin:22px 0 10px;break-after:avoid}
h3{font-size:12pt;color:#1d3557;margin:16px 0 6px;break-after:avoid}p{margin:6px 0 8px}
table{border-collapse:collapse;width:100%;margin:8px 0 12px;font-size:9pt}table,tr{break-inside:avoid}td code{white-space:nowrap}
th{background:#1d3557;color:#fff;text-align:left}th,td{border:1px solid #c8d0da;padding:4px 7px;vertical-align:top}
code{font:.9em Menlo,monospace;background:#eef1f5;padding:0 3px;border-radius:3px;overflow-wrap:anywhere}
pre{background:#eef1f5;padding:8px 10px;border-radius:4px;font:8.6pt/1.4 Menlo,monospace;white-space:pre-wrap;break-inside:avoid}
figure{margin:10px auto 12px;text-align:center;break-inside:avoid}figure img{width:100%;border:1px solid #c8d0da;box-sizing:border-box}
figcaption{font-size:8.7pt;color:#4a5668;margin-top:3px}.ikili{display:flex;gap:10px;align-items:flex-start;break-inside:avoid}.ikili figure{flex:1;margin:8px 0}
.kirp img{aspect-ratio:1140/787;object-fit:cover;object-position:right bottom}
ul{margin:6px 0 10px;padding-left:20px}li{margin:3px 0}
.kapak{text-align:center;padding-top:45mm;break-after:page}.kapak h1{font-size:44pt;color:#1d3557;letter-spacing:6px;margin:30px 0 0}
.kapak .ders{font-size:13pt}.kapak .alt{font-size:18pt;margin:4px}.kapak .alt2{color:#4a5668;margin-bottom:30px}.kapak table{width:70%;margin:30px auto;font-size:11pt}.tarih{margin-top:35px}
.yatay{page:yatay;break-before:page;break-after:page;text-align:center}.yatay img{max-width:100%;height:172mm;object-fit:contain}'''

def ic(s):
    s = html.escape(s, quote=False)
    s = re.sub(r'`([^`]+)`', r'<code>\1</code>', s)
    s = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', s)
    s = re.sub(r'(?<!\*)\*([^*]+)\*(?!\*)', r'<i>\1</i>', s)
    return s

def cevir(md):
    c, L, i = [], md.split('\n'), 0
    while i < len(L):
        s = L[i]
        if s.startswith('```'):
            j = i + 1
            while not L[j].startswith('```'): j += 1
            c.append('<pre>' + html.escape('\n'.join(L[i+1:j])) + '</pre>'); i = j + 1; continue
        if s.startswith('!['):
            f = []
            while i < len(L) and L[i].startswith('!['):
                a, y, b = re.match(r'!\[(.*)\]\((.*?)\)\{(\w+)\}', L[i]).groups()
                # Tam ekran RViz görüntülerinde yalnızca harita alanını göster
                k = ' class="kirp"' if os.path.basename(y).startswith('konum_') else ''
                y = os.path.normpath(os.path.join(BURASI, y))
                assert os.path.exists(y), y
                if b == 'yatay': f.append((b, f'<div class="yatay"><img src="file://{y}"><p>{ic(a)}</p></div>'))
                else:
                    w = '' if b == 'half' else f' style="width:{b}%"'
                    f.append((b, f'<figure{k}{w}><img src="file://{y}"><figcaption>{ic(a)}</figcaption></figure>'))
                i += 1
            t = ''.join(x for _, x in f)
            c.append(f'<div class="ikili">{t}</div>' if f[0][0] == 'half' else t); continue
        if s.startswith('|'):
            j = i
            while j < len(L) and L[j].startswith('|'): j += 1
            r = [[ic(h.strip()) for h in x.strip().strip('|').split('|')] for x in L[i:j]]
            assert all(len(x) == len(r[0]) for x in r), L[i]
            c.append('<table><tr>' + ''.join(f'<th>{h}</th>' for h in r[0]) + '</tr>' + ''.join('<tr>' + ''.join(f'<td>{h}</td>' for h in x) + '</tr>' for x in r[2:]) + '</table>'); i = j; continue
        if s.startswith('- '):
            j = i
            while j < len(L) and L[j].startswith('- '): j += 1
            c.append('<ul>' + ''.join(f'<li>{ic(x[2:])}</li>' for x in L[i:j]) + '</ul>'); i = j; continue
        m = re.match(r'(#{2,3}) (.*)', s)
        if m: c.append(f'<h{len(m[1])}>{ic(m[2])}</h{len(m[1])}>')
        elif s.strip(): c.append(f'<p>{ic(s)}</p>')
        i += 1
    return '\n'.join(c)

if __name__ == '__main__':
    govde = cevir(open(os.path.join(BURASI, 'rapor.md'), encoding='utf-8').read())
    with tempfile.TemporaryDirectory() as g:
        h = os.path.join(g, 'rapor.html')
        open(h, 'w', encoding='utf-8').write(f'<!doctype html><html lang="tr"><meta charset="utf-8"><title>EVLİYA – Final Projesi Raporu</title><style>{CSS}</style>{KAPAK}{govde}</html>')
        subprocess.run([CHROME, '--headless', '--disable-gpu', '--no-pdf-header-footer', f'--user-data-dir={g}/p', f'--print-to-pdf={PDF}', f'file://{h}'], check=True, capture_output=True, timeout=60)
    print('Yazıldı:', PDF)
