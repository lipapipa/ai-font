import sys
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch
from tempfile import TemporaryDirectory
from PIL import Image
from fontTools.ttLib import TTFont
from engine.catalog import FONTS_DIR, ROOT
from engine.jobs import Job, Cancelled, run_worker
from engine.pixel_grid import compact_module
from engine.shape_guard import protected_edit, measure
from engine.stroke_effects import change_weight
from engine.advanced_effects import change_counter_size
from engine.integrated_generation import generate_integrated
from engine.workflow import normalize_spec
from gui.tasks import make_draft_preview, _cached
from fontTools.pens.ttGlyphPen import TTGlyphPen


class ReleaseTests(unittest.TestCase):
    def test_cancel_terminates_running_worker(self):
        job = Job()
        with ThreadPoolExecutor(1) as pool:
            result = pool.submit(job.call,run_worker,[sys.executable,'-c','import time;time.sleep(20)'],
                                 timeout=25,cwd=ROOT)
            self.assertTrue(job.running.wait(4))
            job.cancel()
            with self.assertRaises(Cancelled):
                result.result(4)
            self.assertFalse(job.running.is_set())

    def test_cancel_does_not_publish(self):
        job = Job()
        job.cancel()
        with TemporaryDirectory() as folder:
            with self.assertRaises(Cancelled):
                job.call(generate_integrated,normalize_spec({'base_font':'Tuffy/Tuffy-Regular.ttf'}),Path(folder))
            self.assertEqual(list(Path(folder).iterdir()),[])

    def test_cache_returns_copy_and_invalidates(self):
        _cached.cache_clear()
        self.addCleanup(_cached.cache_clear)
        spec = dict(base_font='Tuffy/Tuffy-Regular.ttf',weight_scale=1.14)
        with patch('gui.tasks._render',return_value=Image.new('L',(2,2),42)) as render:
            first = make_draft_preview(spec)
            first.putpixel((0,0),0)
            self.assertEqual(make_draft_preview(spec).getpixel((0,0)),42)
            self.assertEqual(render.call_count,1)
            make_draft_preview(dict(spec,weight_scale=1.15))
            self.assertEqual(render.call_count,2)

    def test_handjet_module_preserves_fill(self):
        from engine.filled_geometry import filled_region
        for path in (FONTS_DIR/'Handjet/static').glob('*.ttf'):
            with self.subTest(path=path.name), TTFont(path) as font:
                em=font['head'].unitsPerEm
                original=filled_region(font['glyf']['pixel'],em)
                self.assertTrue(compact_module(font))
                reduced = filled_region(font['glyf']['pixel'],em)
                # Collinear Bezier samples introduce ~1e-13 units of roundoff.
                self.assertLess(original.symmetric_difference(reduced).area,1e-7)
                self.assertLess(original.hausdorff_distance(reduced),1e-8)
                self.assertEqual(len(font['glyf']['pixel'].coordinates),4)

    def test_competing_effects(self):
        pen=TTGlyphPen(None)
        for points in ([(0,0),(0,600),(600,600),(600,0)],
                       [(70,70),(530,70),(530,530),(70,530)]):
            pen.moveTo(points[0])
            for point in points[1:]:
                pen.lineTo(point)
            pen.closePath()
        g=pen.glyph()
        _,before=protected_edit(g,1.18,1000,change_weight,{})
        heavy=measure(g,1000)
        changed,_=protected_edit(g,1.3,1000,change_counter_size,{},counter=True,original=before)
        after=measure(g,1000)
        self.assertTrue(changed)
        self.assertLess(after.ink,heavy.ink)
        self.assertGreater(after.ink,before.ink)
        self.assertEqual(after.holes,1)

    def test_caveat_and_lobster(self):
        from fontTools.pens.recordingPen import DecomposingRecordingPen
        for name,c in [('Caveat/static/Caveat-Regular.ttf','б'),('Lobster/Lobster-Regular.ttf','ъ')]:
            with self.subTest(symbol=c),TTFont(FONTS_DIR/name) as font:
                gs=font.getGlyphSet()
                rec=DecomposingRecordingPen(gs)
                gs[font.getBestCmap()[ord(c)]].draw(rec)
                pen=TTGlyphPen(None)
                rec.replay(pen)
                g=pen.glyph()
                em=font['head'].unitsPerEm
                count,before=protected_edit(g,1.35,em,change_weight,{})
                after=measure(g,em)
                self.assertTrue(count)
                self.assertEqual(before.holes,after.holes)
                self.assertGreater(after.ink,before.ink)
