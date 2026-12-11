import unittest
from unittest.mock import Mock,patch
from app.wheel_gesture import ShiftHold
class BackgroundTests(unittest.TestCase):
 def test_shift_hold_without_mouse(self):
  gesture=ShiftHold();self.assertFalse(gesture.update(True,True,10));self.assertFalse(gesture.update(True,True,10.04));self.assertTrue(gesture.update(True,True,10.09));self.assertFalse(gesture.update(True,True,12))
 def test_release_rearms_and_short_press_does_not_trigger(self):
  gesture=ShiftHold();gesture.update(True,True,0);self.assertFalse(gesture.update(False,True,.03));gesture.update(True,True,1);self.assertTrue(gesture.update(True,True,1.4));gesture.update(False,True,2);gesture.update(True,True,3);self.assertTrue(gesture.update(True,True,3.4))
 def test_only_eligible_windows_trigger(self):
  gesture=ShiftHold();self.assertFalse(gesture.update(True,False,1));self.assertFalse(gesture.update(True,False,9));self.assertFalse(gesture.update(True,True,10));self.assertTrue(gesture.update(True,True,10.4))
 def test_tray_queues_native_event_then_opens_popup_from_tk_poll(self):
  import queue
  from app.wheel_tray import Tray
  tray=Tray.__new__(Tray);tray.user=Mock();tray.popup=Mock();tray.on_open=Mock();tray.pending=queue.SimpleQueue()
  def position(pointer):pointer._obj.x=1500;pointer._obj.y=1000
  tray.user.GetCursorPos.side_effect=position;tray.menu();tray.popup.show.assert_not_called()
  tray.poll();tray.popup.show.assert_called_once_with(1500,1000)
  tray.pending.put(('open',None));tray.poll();tray.on_open.assert_called_once()
 def test_open_starts_ui_only(self):
  from app.desktop_wheel import Wheel
  wheel=Wheel.__new__(Wheel);wheel.ui_process=None
  with patch('app.desktop_wheel.subprocess.Popen') as spawn:
   wheel.open_ui();self.assertIn('--ui-only',spawn.call_args.args[0]);self.assertTrue(str(spawn.call_args.args[0][1]).endswith('desktop.py'))
 def test_display_unwithdraws_native_window(self):
  from app.desktop_wheel import Wheel
  wheel=Wheel.__new__(Wheel);wheel.user=Mock();wheel.user.GetMonitorInfoW.return_value=False;wheel.user.MonitorFromPoint.return_value=1;wheel.root=Mock();wheel.canvas=Mock();wheel.down=Mock(return_value=False);wheel.position=Mock(return_value=(500,500));wheel.draw=Mock();wheel.hwnd=42;wheel.animation_id=0
  wheel.display(['sample.png']);wheel.root.deiconify.assert_called_once();wheel.root.update_idletasks.assert_called_once();self.assertTrue(wheel.active);self.assertEqual(wheel.mode,'select');self.assertEqual(wheel.paths,['sample.png'])
if __name__=='__main__':unittest.main()
