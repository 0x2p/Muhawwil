import unittest,tempfile
from pathlib import Path
from unittest.mock import Mock,patch
from app import settings
from app.tray_menu import TrayPopup,render_menu,row_at,popup_position,WIDTH,HEIGHT
from desktop import DesktopAPI
ROOT=Path(__file__).resolve().parents[1]

class TrayMenuTests(unittest.TestCase):
 def test_themes_use_opaque_black_or_white_and_transparent_corners(self):
  for theme,color in [('light',(255,255,255)),('dark',(32,32,36))]:
   image=render_menu(ROOT/'public/Muhawwil.ico',theme)
   self.assertEqual(image.size,(192,140));self.assertEqual(image.getpixel((1,1))[3],0)
   self.assertEqual(image.getpixel((12,44))[:3],color)
   hover=render_menu(ROOT/'public/Muhawwil.ico',theme,0)
   self.assertNotEqual(image.getpixel((12,70)),hover.getpixel((12,70)))
 def test_only_open_close_rows_are_actions(self):
  self.assertEqual(row_at(80,70),0);self.assertEqual(row_at(80,110),1)
  for point in ((80,25),(2,70),(80,139),(80,95)):self.assertIsNone(row_at(*point))
 def test_popup_stays_in_monitor_work_area_including_negative_origin(self):
  for anchor,work in [((1918,1070),(0,0,1920,1040)),((-1800,25),(-1920,0,0,1040)),((0,0),(0,0,1920,1040))]:
   x,y=popup_position(*anchor,work);self.assertGreaterEqual(x,work[0]);self.assertGreaterEqual(y,work[1]);self.assertLessEqual(x+WIDTH,work[2]);self.assertLessEqual(y+HEIGHT,work[3])
 def test_actions_hide_first_then_dispatch_only_chosen_action(self):
  for index in (0,1):
   root=Mock();actions=(Mock(),Mock());popup=TrayPopup(root,'unused',*actions);popup.window=Mock();popup.active=True
   popup.activate(index);self.assertFalse(popup.active);popup.window.withdraw.assert_called_once()
   root.after_idle.assert_called_once_with(actions[index]);actions[index].assert_not_called()
   root.after_idle.call_args.args[0]();actions[index].assert_called_once();actions[1-index].assert_not_called()
 def test_keyboard_navigation_and_dismissal_are_safe(self):
  popup=TrayPopup(Mock(),'unused',Mock(),Mock());popup.active=True;popup.draw=Mock()
  popup.step(1);self.assertEqual(popup.selected,0);popup.step(1);self.assertEqual(popup.selected,1);popup.step(-1);self.assertEqual(popup.selected,0)
  popup.window=Mock();popup.window.__str__=Mock(return_value='.menu');popup.window.focus_displayof.return_value='.menu.canvas'
  popup.check_focus();self.assertTrue(popup.active)
  popup.window.focus_displayof.return_value='.menu2';popup.check_focus();self.assertFalse(popup.active)
  for action in popup.actions:action.assert_not_called()

class ThemeSettingsTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory(dir=ROOT/'test-results');self.folder=Path(self.temp.name);self.patcher=patch.object(settings,'CONFIG',self.folder/'preferences.json');self.patcher.start()
 def tearDown(self):self.patcher.stop();self.temp.cleanup()
 def test_theme_survives_folder_shortcut_changes_and_reload(self):
  self.assertIsNone(settings.load()['theme'])
  self.assertTrue(DesktopAPI().set_theme('dark')['ok'])
  settings.save(str(self.folder/'saved'),'F8');self.assertEqual(settings.load()['theme'],'dark');self.assertEqual(settings.load()['wheelShortcut'],'F8')
  DesktopAPI().set_theme('light');self.assertEqual(settings.load()['theme'],'light');self.assertEqual(settings.load()['wheelShortcut'],'F8');self.assertEqual(settings.load()['outputDirectory'],str(self.folder/'saved'))
 def test_legacy_extra_theme_migrates_to_dark(self):
  settings.CONFIG.write_text('{"theme":"glass","wheelShortcut":"F8"}', encoding='utf-8')
  self.assertEqual(settings.load()['theme'],'dark')
  self.assertEqual(settings.load()['wheelShortcut'],'F8')
  self.assertFalse(DesktopAPI().set_theme('glass')['ok'])
 def test_invalid_theme_does_not_replace_preferences(self):
  settings.set_theme('dark');before=settings.CONFIG.read_bytes()
  self.assertFalse(DesktopAPI().set_theme('rainbow')['ok']);self.assertEqual(settings.CONFIG.read_bytes(),before)

if __name__=='__main__':unittest.main()
