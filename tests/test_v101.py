import unittest
from unittest.mock import Mock, patch
from types import SimpleNamespace
from gui.clipboard_actions import paste, attach
from gui.window import FontEditorWindow
from gui.controls import SliderPanel
from gui.tasks import counter_detail


class Controls(unittest.TestCase):
    def test_paste_session(self):
        widget = Mock()
        widget.clipboard_get.return_value = '  03afb18cb3c4\r\n'
        self.assertEqual(paste(widget, session_id=True),'break')
        widget.delete.assert_called_once_with(0,'end')
        widget.insert.assert_called_once_with(0,'03afb18cb3c4')

    def test_ru_windows_binding(self):
        widget = Mock()
        widget.tk.call.return_value='win32'
        widget.clipboard_get.return_value='Заголовок\r\nКисть'
        widget.tag_ranges.return_value=('1.0','1.4')
        with patch('gui.clipboard_actions.tk.Menu'), patch('gui.clipboard_actions.ttk.Button'):
            attach(widget, Mock())
        keys={call.args[0]:call.args[1] for call in widget.bind.call_args_list}
        for name in ['Cyrillic_em','v','??']:
            widget.reset_mock()
            self.assertEqual(keys['<Control-KeyPress>'](SimpleNamespace(keysym=name,keycode=86)), 'break')
            widget.insert.assert_called_once_with('insert','Заголовок\nКисть')
            widget.delete.assert_called_once_with('sel.first','sel.last')
        self.assertIsNone(keys['<Control-KeyPress>'](SimpleNamespace(keysym='a',keycode=65)))

    def test_detail_mode(self):
        window=Mock()
        window.session.params={'counter_scale':1}
        window.sliders.get_values.return_value={'counter_scale':.7}
        window.session.set_slider.return_value=True
        FontEditorWindow._save_sliders(window,True)
        window._set_detail.assert_called_once_with(True)
        window._schedule_draft_preview.assert_called_once()

    def test_preset(self):
        panel=Mock()
        panel.variables={'counter_scale':Mock()}
        notify=Mock()
        SliderPanel._preset(panel,1.3,notify)
        panel.variables['counter_scale'].set.assert_called_once_with(1.3)
        notify.assert_called_once()

    def test_brush(self):
        spec=dict(base_font='Comforter_Brush/ComforterBrush-Regular.ttf',weight_scale=1.25,slant=8,script='both')
        lo,a=counter_detail(dict(spec,counter_scale=.70))
        hi,b=counter_detail(dict(spec,counter_scale=1.30))
        self.assertEqual(lo.crop((0,0,1120,400)).tobytes(),hi.crop((0,0,1120,400)).tobytes())
        self.assertNotEqual(lo.crop((0,470,1120,800)).tobytes(),hi.crop((0,470,1120,800)).tobytes())
        self.assertIn('о',a)
        self.assertIn('8',b)
