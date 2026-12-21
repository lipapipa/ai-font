"""Confirm full/draft pixel equality and time cache hits with both effects enabled."""
import csv
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from engine.catalog import OUTPUT_DIR
from engine.workflow import normalize_spec
from engine.integrated_generation import generate_integrated
from gui.tasks import make_draft_preview, read_preview, _cached
from demo_v10 import CASES

def main():
    OUTPUT_DIR.mkdir(exist_ok=True)
    names=list(dict.fromkeys([c[0] for c in CASES]+[
        'Tuffy/Tuffy-Regular.ttf', 'Comforter_Brush/ComforterBrush-Regular.ttf',
        'Rubik_Scribble/RubikScribble-Regular.ttf']))
    failures=[]
    with TemporaryDirectory(dir=OUTPUT_DIR) as tmp, (OUTPUT_DIR/'preview_check.csv').open('w',newline='') as fp:
        out=csv.writer(fp)
        out.writerow(['font','full_s','draft_s','cached_s','pixels_match'])
        for name in names:
            spec=normalize_spec(dict(base_font=name,weight_scale=1.18,counter_scale=1.15))
            _cached.cache_clear()
            try:
                start=perf_counter()
                full=read_preview(generate_integrated(spec,Path(tmp)))
                middle=perf_counter()
                draft=make_draft_preview(spec)
                end=perf_counter()
                again=make_draft_preview(spec)
                cached=perf_counter()-end
                match=full.tobytes()==draft.tobytes()==again.tobytes()
                row=[name,round(middle-start,4),round(end-middle,4),round(cached,4),match]
                if not match:
                    failures.append(name)
            except Exception as exc:
                failures.append(name)
                row=[name,'','','',str(exc)]
            out.writerow(row)
            fp.flush()
            print(row,flush=True)
    if failures:
        raise RuntimeError(failures)

if __name__=='__main__':
    main()
