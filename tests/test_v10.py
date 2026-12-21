import importlib.util
import tempfile
import unittest
from pathlib import Path
from dataclasses import asdict
from PIL import Image
from fontTools.pens.ttGlyphPen import TTGlyphPen
from engine.advanced_generator import AdvancedConfig
from engine.advanced_effects import change_counter_size
from engine.stroke_effects import change_weight
from engine.integrated_generation import generate_integrated
from engine.preview import create_preview
from engine.catalog import FONTS_DIR
from engine.ttf_validation import validate_ttf

def ring(low, high):
    pen = TTGlyphPen(None)
    for path in [[(0,0),(0,400),(400,400),(400,0)],
                 [(low,low),(high,low),(high,high),(low,high)]]:
        pen.moveTo(path[0])
        for p in path[1:]:
            pen.lineTo(p)
        pen.closePath()
    return pen.glyph()

class V10Tests(unittest.TestCase):
    def test_narrow_counter(self):
        glyph = ring(185,215)
        stats = {}
        change_weight(glyph,1.35,1000,stats)
        self.assertTrue(stats['weight_limited'])
        self.assertLess(glyph.coordinates[4][0],glyph.coordinates[5][0])
        self.assertGreater(glyph.coordinates[4][0],185)

    def test_thinning(self):
        glyph = ring(14,386)
        change_weight(glyph,.75,1000)
        self.assertGreater(glyph.coordinates[4][0],glyph.coordinates[0][0])
        self.assertGreater(glyph.coordinates[0][0],0)

    def test_rounding_no_change(self):
        glyph = ring(150,250)
        stats = {}
        self.assertEqual(change_counter_size(glyph,1.001,1000,stats),0)
        self.assertEqual(stats["effective_scale"],1.)

    def test_preview_and_export(self):
        src = FONTS_DIR / 'Tuffy/Tuffy-Regular.ttf'
        if not src.exists(): self.skipTest("Tuffy missing")
        spec = dict(asdict(AdvancedConfig(width=.93,slant=8,spacing=5)),
                    script='auto',base_font=src.relative_to(FONTS_DIR).as_posix())
        with tempfile.TemporaryDirectory() as tmp:
            full = generate_integrated(spec,Path(tmp))
            draft = generate_integrated(spec,Path(tmp),draft=True)
            self.assertEqual(validate_ttf(full,src)['lost_unicode_mappings'],0)
            self.assertLess(validate_ttf(draft)['glyphs_total'],validate_ttf(full)['glyphs_total'])
            with Image.open(create_preview(full)) as a, Image.open(create_preview(draft)) as b:
                self.assertEqual(a.tobytes(),b.tobytes())

    @unittest.skipUnless(importlib.util.find_spec("shapely"),"needs shapely")
    def test_separate_components(self):
        from engine.filled_geometry import change_filled_weight, filled_region, polygons
        pen = TTGlyphPen(None)
        for x in (0,108):
            pen.moveTo((x,0)); pen.lineTo((x,400)); pen.lineTo((x+100,400))
            pen.lineTo((x+100,0)); pen.closePath()
        glyph = pen.glyph()
        self.assertGreater(change_filled_weight(glyph,1.35,1000,{}),0)
        self.assertEqual(len(polygons(filled_region(glyph,1000))),2)

    def test_caveat_adaptive_measurement(self):
        from fontTools.ttLib import TTFont
        src = FONTS_DIR / 'Caveat/static/Caveat-Regular.ttf'
        if not src.exists(): self.skipTest("Caveat missing")
        with TTFont(src) as font:
            g = font['glyf'][font.getBestCmap()[ord('A')]]
            before = list(g.coordinates)
            stats = {}
            self.assertGreater(change_counter_size(g,1.3,font['head'].unitsPerEm,stats),0)
            self.assertTrue(stats['adaptive_flatten'])
            self.assertNotEqual(list(g.coordinates),before)
