import json,unittest,tempfile
from pathlib import Path
from unittest.mock import patch,Mock
from app import settings
from app.keybind import normalize,is_pressed
from app.wheel_gesture import ShiftHold
from desktop import DesktopAPI

class ShortcutSettingsTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[1]/'test-results');self.root=Path(self.temp.name)
  self.patcher=patch.object(settings,'CONFIG',self.root/'preferences.json');self.patcher.start()
 def tearDown(self):self.patcher.stop();self.temp.cleanup()

 def test_old_settings_default_to_shift_and_folder_edit_preserves_binding(self):
  settings.CONFIG.write_text(json.dumps({'outputDirectory':str(self.root/'old')}),encoding='utf-8')
  self.assertEqual(settings.load()['wheelShortcut'],'Shift')
  settings.save(str(self.root/'first'),'ctrl+shift+k')
  settings.save(str(self.root/'second'))
  self.assertEqual(settings.load()['wheelShortcut'],'Ctrl+Shift+K')

 def test_api_save_reload_and_bad_shortcut_leaves_saved_settings_intact(self):
  result=DesktopAPI().save_settings(str(self.root/'out'),'F8')
  self.assertTrue(result['ok']);self.assertEqual(DesktopAPI().get_settings()['wheelShortcut'],'F8')
  before=settings.CONFIG.read_bytes()
  self.assertFalse(DesktopAPI().save_settings(str(self.root/'out'),'Escape')['ok'])
  self.assertEqual(settings.CONFIG.read_bytes(),before)

 def test_corrupt_shortcut_uses_default(self):
  for payload in ({'wheelShortcut':'bad++binding'},{'wheelShortcut':None},[]):
   settings.CONFIG.write_text(json.dumps(payload),encoding='utf-8')
   self.assertEqual(settings.load()['wheelShortcut'],'Shift')

 def test_background_refreshes_binding_and_rearms_hold_without_restart(self):
  from app.desktop_wheel import Wheel
  wheel=Wheel.__new__(Wheel);wheel.shortcut='Shift';wheel.shortcut_checked=0;wheel.gesture=ShiftHold();wheel.write_status=Mock()
  wheel.gesture.update(True,True,1);self.assertTrue(wheel.gesture.update(True,True,1.4))
  settings.save(str(self.root/'out'),'Ctrl+K');wheel.refresh_shortcut(3)
  self.assertEqual(wheel.shortcut,'Ctrl+K');self.assertFalse(wheel.gesture.fired);wheel.write_status.assert_called_once()

class ShortcutKeyTests(unittest.TestCase):
 def test_canonical_keys_and_combinations(self):
  for before,after in [('shift','Shift'),(' alt + control + k ','Ctrl+Alt+K'),('F12','F12'),('space','Space'),('7','7'),('ctrl+shift','Ctrl+Shift')]:self.assertEqual(normalize(before),after)
  for bad in ('',None,'Ctrl+Ctrl','K+J','Win+K','F13','Escape','Enter','Ctrl++K'):
   with self.assertRaises(ValueError):normalize(bad)

 def test_only_exact_chord_is_active(self):
  down=lambda keys:lambda code:code in keys
  self.assertTrue(is_pressed('Shift',down({0x10})))
  self.assertFalse(is_pressed('Shift',down({0x10,0x11})))
  self.assertTrue(is_pressed('Ctrl+Shift+K',down({0x10,0x11,ord('K')})))
  self.assertFalse(is_pressed('Ctrl+Shift+K',down({0x11,ord('K')})))
  self.assertFalse(is_pressed('F8',down({0x77,0x5B})))
  gesture=ShiftHold()
  self.assertFalse(gesture.update(is_pressed('F8',down({0x77})),True,1))
  self.assertTrue(gesture.update(is_pressed('F8',down({0x77})),True,1.4))

if __name__=='__main__':unittest.main()
