import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine.service import list_fonts, render

FONT = 'Caveat/static/Caveat-Regular.ttf'


class ServiceTest(unittest.TestCase):
    def test_public_catalog(self):
        item = next(f for f in list_fonts() if f['id'] == FONT)
        self.assertTrue(item['cyrillic'])
        self.assertNotIn('source', item)

    def test_invalid_bodies_never_start_worker(self):
        with patch('engine.service.generate_integrated') as generate:
            for body in [None, {}, {'base_font': '../a.ttf'}, {'base_font': FONT, 'output_root': '.'},
                         {'base_font': FONT, 'weight_scale': 20}, {'base_font': FONT,'draft':True}]:
                with self.subTest(body=body), self.assertRaises(ValueError):
                    render(body)
            generate.assert_not_called()

    def test_render_without_network(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = render({'base_font': FONT, 'script':'both', 'weight_scale':1.12,
                             'counter_scale':1.15}, output_root=Path(tmp))
            self.assertEqual(result.ttf.parent, Path(tmp).resolve()/result.version)
            for path in [result.ttf, result.preview, result.geometry, result.quality]:
                self.assertGreater(path.stat().st_size,0)
            report = json.loads(result.quality.read_text(encoding='utf8'))
            self.assertEqual(report['status'], 'ok')
            self.assertEqual(report['lost_unicode_mappings'],0)
