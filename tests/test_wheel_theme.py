import unittest
from pathlib import Path
from unittest.mock import Mock,patch
from app.desktop_wheel import Wheel
from app.wheel_surface import render,native_surface,PALETTES

class WheelThemeTests(unittest.TestCase):
 def wheel(self):
  wheel=Wheel.__new__(Wheel)
  wheel.root=Mock();wheel.canvas=Mock();wheel.user=Mock();wheel.user.GetMonitorInfoW.return_value=0
  wheel.hwnd=42;wheel.position=Mock(return_value=(400,400));wheel.down=Mock(return_value=False)
  wheel.reduced_motion=Mock(return_value=True);wheel.draw=Mock();wheel.start_opening=Mock()
  wheel.shortcut='Shift';wheel.shortcut_checked=0;wheel.write_status=Mock();wheel.active=False;wheel.animation_id=0
  return wheel

 def test_open_uses_app_theme_without_querying_windows_theme(self):
  for theme in ['light','dark']:
   wheel=self.wheel()
   with patch('app.desktop_wheel.settings.load',return_value={'theme':theme}),patch('app.desktop_wheel.choices',return_value=[{'label':'PNG'}]),patch('app.desktop_wheel.selection_info',return_value=('JPG','1 MB')),patch('winreg.OpenKey',side_effect=AssertionError('Do not override the app theme with Windows')):
    wheel.display([Path('sample.jpg')])
   self.assertEqual(wheel.wheel_theme,theme);wheel.draw.assert_called_once();self.assertTrue(wheel.active)

 def test_visible_wheel_repaints_only_for_theme_changes_and_preserves_selection_and_animation(self):
  wheel=self.wheel();wheel.active=True;wheel.wheel_theme='dark';wheel.weights=[.2,.8];wheel.paths=['sample.jpg'];wheel.highlight=1;wheel.open_scale=.96;wheel.open_rotation=-3;wheel.animation_id=9
  before=(wheel.weights,wheel.paths,wheel.highlight,wheel.open_scale,wheel.open_rotation,wheel.animation_id)
  with patch('app.desktop_wheel.settings.load',return_value={'wheelShortcut':'Shift','theme':'light'}) as read:
   wheel.refresh_shortcut(1);self.assertEqual(wheel.wheel_theme,'light');wheel.draw.assert_called_once()
   wheel.refresh_shortcut(1.1);self.assertEqual(read.call_count,1)
   wheel.refresh_shortcut(1.6);self.assertEqual(read.call_count,2);wheel.draw.assert_called_once()
   read.return_value={'wheelShortcut':'Shift','theme':'dark'};wheel.refresh_shortcut(2.2);self.assertEqual(wheel.draw.call_count,2);self.assertEqual(wheel.wheel_theme,'dark')
  self.assertEqual(before,(wheel.weights,wheel.paths,wheel.highlight,wheel.open_scale,wheel.open_rotation,wheel.animation_id))
  wheel.start_opening.assert_not_called();wheel.write_status.assert_not_called()

 def test_hidden_wheel_updates_theme_without_drawing_or_creating_timers(self):
  wheel=self.wheel();wheel.wheel_theme='dark'
  with patch('app.desktop_wheel.settings.load',return_value={'wheelShortcut':'Shift','theme':'light'}):wheel.refresh_shortcut(1)
  self.assertEqual(wheel.wheel_theme,'light');wheel.draw.assert_not_called();wheel.root.after.assert_not_called()

 def test_actual_surfaces_have_the_selected_palette_and_transparent_corners(self):
  for theme in ['light','dark']:
   image=render(('PNG','PDF'),[0,0],theme,info=('JPG','1 MB'))
   self.assertEqual(image.getpixel((100,132))[:3],tuple(bytes.fromhex(PALETTES[theme]['center'][1:])))
   self.assertEqual(image.getpixel((0,0))[3],0);self.assertEqual(native_surface(image).getpixel((0,0)),(1,2,3))
