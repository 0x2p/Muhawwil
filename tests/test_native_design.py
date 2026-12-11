import unittest
from app.shell_selection import SHELL_CLASSES,selection_script
from app.wheel_animation import ease,mix
class NativeDesignTests(unittest.TestCase):
 def test_desktop_and_explorer_eligible(self):
  self.assertTrue({'Progman','WorkerW','CabinetWClass'}.issubset(SHELL_CLASSES));self.assertNotIn('Chrome_WidgetWin_1',SHELL_CLASSES)
 def test_desktop_selection_uses_shell_desktop_view(self):
  script=selection_script(123,True);self.assertIn('FindWindowSW',script);self.assertIn('SelectedItems()',script);self.assertNotIn('Get-Clipboard',script)
 def test_explorer_selection_scoped_to_window(self):
  script=selection_script(123);self.assertIn('HWND -eq 123',script);self.assertNotIn('FindWindowSW',script)
 def test_animation_endpoints_and_midpoint(self):
  self.assertEqual(ease(0),0);self.assertEqual(ease(1),1);self.assertGreater(ease(.5),.5);self.assertEqual(mix('#000000','#ffffff',.5),'#808080');self.assertEqual(mix('#f3f0ff','#5b3ee4',1),'#5b3ee4')
if __name__=='__main__':unittest.main()
