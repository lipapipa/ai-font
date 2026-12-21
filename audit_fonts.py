"""Run a bounded full export and validation per catalog entry, without API calls."""
import argparse, csv, json, os, subprocess, sys, tempfile, time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
from engine.catalog import FONTS_DIR, ROOT
from engine.ttf_validation import validate_ttf

CONFIG = dict(weight_scale=1.18, counter_scale=1.15)

def check(name, timeout):
    start = time.monotonic()
    source = FONTS_DIR / name
    row = dict(font=name, status='error', seconds='', glyphs='', counters='', weight='', limited='', skipped='', geometry_errors='', error='')
    try:
        if not source.resolve().is_relative_to(FONTS_DIR.resolve()):
            raise ValueError('invalid font path')
        with tempfile.TemporaryDirectory() as tmp:
            proc = subprocess.run([sys.executable, '-X', 'utf8', str(ROOT/'integrated_worker.py'),
                                   str(source), tmp, json.dumps(CONFIG)], capture_output=True,
                                  encoding='utf8', errors='replace', timeout=timeout)
            if proc.returncode:
                raise RuntimeError(proc.stderr[-450:])
            path, = Path(tmp).glob('advanced_*/result.ttf')
            report = validate_ttf(path,source)
            data = json.loads(path.with_name('advanced_report.json').read_text('utf8'))
            row.update(status=report['status'], glyphs=report['glyphs_total'],
                       counters=data['counter_contours_changed'], weight=data['weight_changed_contours'],
                       limited=data.get('weight_limited_glyphs',''), skipped=data['effect_complexity_skipped']['weight'],
                       geometry_errors=data['filled_geometry_v8']['errors'])
    except subprocess.TimeoutExpired:
        row['status']='timeout'
    except Exception as exc:
        row['error']=' '.join(str(exc).split())[-450:]
    row['seconds']=round(time.monotonic()-start,3)
    return row

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--jobs', type=int, default=4)
    parser.add_argument('--timeout', type=int, default=90)
    parser.add_argument('--out',type=Path, default=ROOT/'output/audit.csv')
    parser.add_argument('--retry',type=Path,help='CSV to retry failed entries')
    args=parser.parse_args()
    fonts=[r['id'] for r in json.loads((ROOT/'font_catalog.json').read_text('utf8')) if r['can_generate']]
    if args.retry:
        with args.retry.open(encoding='utf-8-sig') as handle:
            retry={r['font'] for r in csv.DictReader(handle) if r['status']!='ok'}
        fonts=[f for f in fonts if f in retry]
    args.out.parent.mkdir(exist_ok=True,parents=True)
    with args.out.open('x',encoding='utf-8-sig',newline='') as out, ThreadPoolExecutor(max_workers=args.jobs) as pool:
        tasks=[pool.submit(check,f,args.timeout) for f in fonts]
        for i,task in enumerate(as_completed(tasks),1):
            row=task.result()
            if i==1:
                writer=csv.DictWriter(out,fieldnames=row.keys())
                writer.writeheader()
            writer.writerow(row)
            out.flush()
            if i%20==0 or row['status']!='ok' or i==len(tasks):
                print(i,len(tasks),row['font'],row['status'],flush=True)
if __name__=='__main__':
    main()
