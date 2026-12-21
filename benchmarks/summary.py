"""Merge the latest checks by catalog ID and build the offline release report."""
from pathlib import Path
import argparse
import csv
import json
import statistics
import html
import shutil

ROOT=Path(__file__).resolve().parents[1]


def rows(path):
    with path.open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('demo',type=Path)
    parser.add_argument('audits',nargs='+',type=Path)
    parser.add_argument('--dest',type=Path,default=ROOT/'output/release')
    args=parser.parse_args()
    args.dest.mkdir(exist_ok=True,parents=True)
    records={r['font']:r for path in args.audits for r in rows(path)}
    fonts=[r['id'] for r in json.loads((ROOT/'font_catalog.json').read_text('utf8')) if r['can_generate']]
    if set(fonts)!=set(records):
        raise ValueError(f'Got {len(records)} results for {len(fonts)} catalog entries')
    with (args.dest/'catalog.csv').open('w',encoding='utf-8-sig',newline='') as out:
        writer=csv.DictWriter(out,fieldnames=records[fonts[0]].keys())
        writer.writeheader()
        writer.writerows(records[f] for f in fonts)
    ok=[r for r in records.values() if r['status']=='ok']
    none=[r['font'] for r in ok if int(r['counters'])==0]
    timings=sorted(float(r['seconds']) for r in ok)
    details=''.join('<li>'+html.escape(n)+'</li>' for n in none)
    preview=ROOT/'output/preview_check.csv'
    data=rows(preview)
    full,draft,cache=[statistics.median(float(r[k]) for r in data) for k in ('full_s','draft_s','cached_s')]
    table=''.join(f"""<tr><td>{html.escape(r['font'].split('/')[0])}</td><td>{float(r['full_s']):.2f}</td>
    <td>{float(r['draft_s']):.2f}</td><td>{float(r['cached_s'])*1000:.1f}</td>
    <td>{'Да' if r['pixels_match']=='True' else 'Нет'}</td></tr>""" for r in data)
    extra=f"""<style>table{{width:100%;font-size:clamp(11px,1.6vw,15px);border-collapse:collapse}}td,th{{text-align:right;padding:8px 2px;border-bottom:1px solid #dae1e3}}td:first-child,th:first-child{{text-align:left}}li{{overflow-wrap:anywhere}}</style>
    <article><h2>Проверка каталога V10</h2><p>Полный экспорт прошёл проверку для <b>{len(ok)} из {len(fonts)}</b> статических TTF. Жирность 1,18 и просвет 1,15. Проверены таблицы, набор символов Unicode и пробная отрисовка на 16, 48 и 96 пикселях. Визуальная оценка каждой буквы остаётся отдельной задачей.</p>
    <p>При параллельной проверке медианное время составило {statistics.median(timings):.2f} с. 95% успешных запусков заняли до {statistics.quantiles(timings,n=100,method='inclusive')[94]:.2f} с. В ходе доработки часть каталога проверялась повторно. В сводке использован последний результат каждого шрифта.</p>
    <details><summary>Просветы остались без изменения у {len(none)} шрифтов</summary><ul>{details}</ul></details></article>
    <article><h2>Скорость предпросмотра V10</h2>
    <p>Медианы по {len(data)} шрифтам. Полная генерация и PNG — {full:.2f} с, черновик — {draft:.2f} с, повтор тех же настроек — {cache*1000:.1f} мс. По одному запуску на шрифт при параллельной нагрузке. Последняя колонка сравнивает пиксели полного и обоих черновых изображений.</p>
    <table><tr><th>Шрифт</th><th>Полный, с</th><th>Черновик, с</th><th>Кэш, мс</th><th>Совпали</th></tr>{table}</table></article>"""
    report=(args.demo/'comparison.html').read_text('utf8').replace('</html>',extra+'</html>')
    (args.dest/'V10_Comparison.html').write_text(report,'utf8')
    shutil.copyfile(args.demo/'metrics.csv',args.dest/'examples.csv')
    shutil.copyfile(preview,args.dest/'preview.csv')
    print(len(ok),len(none),none,full,draft,cache)
    print('Errors',[(r['font'],r['status']) for r in records.values() if r['status']!='ok'])
    print('Geometry errors',sum(int(r['geometry_errors']) for r in ok))

if __name__=='__main__':
    main()
