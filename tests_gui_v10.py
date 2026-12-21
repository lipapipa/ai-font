"""Run with python -m unittest tests_gui_v10 on a desktop with Tk."""
import tempfile
import unittest
import time
from pathlib import Path
from unittest.mock import patch

from gui.window import FontEditorWindow
from advanced_gui import AdvancedEditor
from engine.jobs import Job
from engine.advanced_generator import AdvancedConfig
from engine.catalog import FONTS_DIR


class WindowTests(unittest.TestCase):
    def test_main_window(self):
        app=FontEditorWindow()
        app.withdraw()
        try:
            app.update()
            self.assertFalse(app.busy)
            self.assertEqual(str(app.cancel_button['state']), 'disabled')
        finally:
            app._close()

    def test_manual_cancel(self):
        with patch('advanced_gui.messagebox.showerror') as error:
            app=AdvancedEditor()
            app.withdraw()
            try:
                app.font_name.set('Caveat/static/Caveat-Regular.ttf')
                app._start()
                self.assertIsNotNone(app.pending)
                self.assertTrue(app.job.running.wait(4))
                app._cancel()
                deadline=time.monotonic()+8
                while app.pending and time.monotonic()<deadline:
                    app.update()
                    time.sleep(.025)
                self.assertIsNone(app.pending)
                self.assertIn('отменена',app.status_var.get())
                self.assertEqual(str(app.generate_button['state']),'normal')
                error.assert_not_called()
            finally:
                app._close()

    def test_manual_save(self):
        with tempfile.TemporaryDirectory() as tmp:
            import advanced_gui
            from engine.catalog import ROOT
            from engine.ttf_validation import validate_ttf
            source=FONTS_DIR/'Tuffy/Tuffy-Regular.ttf'
            # Keep the original worker location but redirect its staging area.
            with patch.object(advanced_gui, 'OUTPUT_ROOT', Path(tmp)):
                ttf,png,report=Job().call(AdvancedEditor._work,source,AdvancedConfig(weight_scale=1.1,counter_scale=1.1))
                self.assertTrue(ttf.is_relative_to(Path(tmp)))
                self.assertTrue(png.exists())
                self.assertTrue(ttf.with_name('quality_report.json').is_file())
                self.assertEqual(validate_ttf(ttf,source)['lost_unicode_mappings'],0)
