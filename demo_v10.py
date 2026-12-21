"""Generate comparable full V9 and V10 TTFs and an offline visual report."""
import argparse
import base64
import csv
import html
import io
import json
import statistics
import subprocess
import sys
import time
import webbrowser
from pathlib import Path
from tempfile import mkdtemp

from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont
from engine.catalog import FONTS_DIR, ROOT
from engine.ttf_validation import validate_ttf

CASES = [
    ('Caveat/static/Caveat-Regular.ttf', .75, 1., 'АВРФабв68'),
    ('Inter/static/Inter_18pt-Regular.ttf', 1.35, 1., 'ВОРФаеё8'),
    ('Caveat/static/Caveat-Regular.ttf', 1., 1.30, 'АБРФяр08'),
    ('Lobster/Lobster-Regular.ttf', 1.18, 1.15, 'ВОРФЯао8'),
    ('Rubik_Bubbles/RubikBubbles-Regular.ttf', 1.18, 1.15, 'АВОРФЯ08'),
    ('Handjet/static/Handjet-Regular.ttf', 1.18, 1.15, 'АВОРФЯ08'),
]


def run(root, src, dest, params, timeout):
    start = time.perf_counter()
    proc = subprocess.run([sys.executable, '-X', 'utf8', str(root/'integrated_worker.py'),
                           str(src), str(dest), json.dumps(params)], cwd=root, capture_output=True,
                          encoding='utf8', errors='replace', timeout=timeout)
    if proc.returncode:
        raise RuntimeError(proc.stderr[-500:])
    path, = dest.glob('advanced_*/result.ttf')
    report = validate_ttf(path, src)
    duration = time.perf_counter()-start
    path.with_name('quality_report.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),'utf8')
    return path, duration


def specimen(path, sample):
    face = ImageFont.truetype(str(path), 168)
    img = Image.new('L', (len(sample)*210, 268), 255)
    draw = ImageDraw.Draw(img)
    for i, char in enumerate(sample):
        draw.text((105+210*i,190),char,fill=16,font=face,anchor='ms')
    stream=io.BytesIO()
    img.save(stream, format='PNG')
    return base64.b64encode(stream.getvalue()).decode('ascii')


def inspect(path, sample):
    import numpy as np
    import cv2
    face = ImageFont.truetype(str(path),384)
    result = {}
    for c in sample:
        mask = face.getmask(c, mode='L')
        ink = np.pad((np.asarray(mask).reshape(mask.size[::-1])>=128).astype('uint8'),2)
        def areas(bitmap):
            return cv2.connectedComponentsWithStats(bitmap,connectivity=8)[2][1:,4]
        white=areas(1-ink)[1:]
        result[c] = (int(ink.sum()),int((areas(ink)>=16).sum()),
                     int((white>=16).sum()),int(white[white>=16].sum()))
    return result


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--all',action='store_true',help='Include decorative fonts and Handjet')
    parser.add_argument('--no-open',action='store_true')
    parser.add_argument('--repeat',type=int,default=1,choices=range(1,11))
    parser.add_argument('--timeout',type=int,default=90)
    parser.add_argument('--font',help='Relative TTF inside fonts/base')
    parser.add_argument('--weight',type=float,default=1.18)
    parser.add_argument('--counter',type=float,default=1.15)
    args=parser.parse_args()
    cases=CASES if args.all else CASES[:4]
    if args.font:
        cases=[(args.font,args.weight,args.counter,'АВОРФЯаяABOeg068')]
    output=ROOT/'output'
    output.mkdir(exist_ok=True)
    target=Path(mkdtemp(prefix='demo_',dir=output))
    print(target,flush=True)
    cards=[]
    errors=0
    template=(ROOT/'benchmarks/template.html').read_text('utf8')
    with (target/'metrics.csv').open('w',newline='',encoding='utf-8-sig') as file:
        writer=csv.writer(file)
        writer.writerow(['font','weight','counter','version','char','ink','parts','holes','white','seconds','changed_topology'])
        for index,(name,weight,counter,letters) in enumerate(cases,1):
            src=(FONTS_DIR/name).resolve()
            if not src.is_relative_to(FONTS_DIR.resolve()):
                raise ValueError('Use a font inside fonts/base')
            with TTFont(src) as f:
                cmap=f.getBestCmap()
                sample=''.join(c for c in letters if ord(c) in cmap)
            if not sample:
                raise ValueError('Нет символов для сравнения')
            print(f'[{index}/{len(cases)}] {name}',flush=True)
            params=dict(weight_scale=weight,counter_scale=counter)
            variants={'V9':ROOT/'benchmarks/v9','V10':ROOT}
            results={'Исходник':(src,[])}
            failures={}
            for attempt in range(args.repeat):
                order=list(variants)
                if attempt%2:
                    order.reverse()
                for label in order:
                    if label in failures:
                        continue
                    dest=target/str(index)/label/str(attempt+1)
                    try:
                        path,seconds=run(variants[label],src,dest,params,args.timeout)
                        results[label]=(path,results.get(label,(None,[]))[1]+[seconds])
                        print(f'   {label}: {seconds:.2f} s',flush=True)
                    except (RuntimeError, ValueError, OSError, subprocess.TimeoutExpired) as exc:
                        failures[label]=f'Тайм-аут {args.timeout} с' if isinstance(exc,subprocess.TimeoutExpired) else str(exc)
                        print(label,failures[label],flush=True)
                        errors+=1
            base=inspect(src,sample)
            rows=[]
            for label in ['Исходник','V9','V10']:
                if label in failures:
                    rows.append(f'<div><b>{label}</b> {html.escape(failures[label])}</div>')
                    continue
                path,times=results[label]
                metrics=inspect(path,sample)
                seconds=round(statistics.median(times),3) if times else ''
                flags=[]
                for c,values in metrics.items():
                    changed=values[1:3]!=base[c][1:3]
                    if changed:
                        flags.append(c)
                    writer.writerow([name,weight,counter,label,c,*values,seconds,int(changed)])
                text='Проверьте форму букв '+', '.join(flags) if flags else 'Число частей и просветов сохранено'
                area=sum(m[0] for m in metrics.values())/sum(m[0] for m in base.values())-1
                info=f'{seconds} с · заливка {area:+.1%} · {text}' if times else 'До обработки'
                rows.append(f'<div><header><b>{label}</b> {info}</header><img alt="{label} · {sample}" src="data:image/png;base64,{specimen(path,sample)}"></div>')
            cards.append(f'<article><h2>{index:02} &nbsp; {html.escape(src.stem)}</h2><p>Жирность × {weight} &nbsp; · &nbsp; Просвет × {counter}</p>{"".join(rows)}</article>')
            file.flush()
            report=target/'comparison.html'
            report.write_text(template.replace('<!--cards-->',''.join(cards)).replace('REPEATS',str(args.repeat)),encoding='utf8')
    print(report,flush=True)
    if not args.no_open:
        webbrowser.open(report.as_uri())
    return int(bool(errors))


if __name__=='__main__':
    raise SystemExit(main())
