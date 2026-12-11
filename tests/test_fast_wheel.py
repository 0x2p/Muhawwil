import queue,unittest
from unittest.mock import Mock,patch
from app.wheel_gesture import ShiftHold
from app.desktop_wheel import Wheel
from app.wheel_surface import CENTER,opening_point,opening_surface,render,native_surface

class FastWheelTests(unittest.TestCase):
 def wheel(self):
  wheel=Wheel.__new__(Wheel);wheel.closing=False;wheel.busy=False;wheel.active=False;wheel.seeking=False;wheel.ready_selection=None;wheel.selection_id=0
  wheel.tray=Mock();wheel.shortcut='Shift';wheel.gesture=ShiftHold();wheel.events=queue.Queue();wheel.refresh_shortcut=Mock();wheel.position=Mock(return_value=(100,100));wheel.root=Mock();wheel.user=Mock();wheel.user.GetForegroundWindow.return_value=42
  def shell(hwnd,buffer,length):buffer.value='CabinetWClass'
  wheel.user.GetClassNameW.side_effect=shell;wheel.down=lambda key:key==0x10;wheel.display=Mock();wheel.notice=Mock()
  wheel.find_selection=Mock(side_effect=lambda hwnd,desktop,identifier:wheel.events.put(('paths',(['sample.png'],hwnd,identifier))))
  return wheel
 def test_selection_starts_on_keydown_but_opens_only_after_fast_hold(self):
  wheel=self.wheel()
  with patch('app.desktop_wheel.threading.Thread') as worker,patch('app.desktop_wheel.time.monotonic') as clock:
   worker.return_value.start.side_effect=lambda:wheel.find_selection(*worker.call_args.kwargs['args'])
   clock.return_value=10;wheel.tick();wheel.find_selection.assert_called_once();wheel.display.assert_not_called()
   clock.return_value=10.04;wheel.tick();wheel.display.assert_not_called()
   clock.return_value=10.09;wheel.tick();wheel.display.assert_called_once_with(['sample.png']);self.assertEqual(worker.call_count,1)
   self.assertEqual(wheel.root.after.call_args.args[0],16)
 def test_quick_release_discards_selection(self):
  wheel=self.wheel()
  with patch('app.desktop_wheel.threading.Thread') as worker,patch('app.desktop_wheel.time.monotonic') as clock:
   worker.return_value.start.side_effect=lambda:wheel.find_selection(*worker.call_args.kwargs['args'])
   clock.return_value=1;wheel.tick();wheel.down=lambda key:False
   clock.return_value=1.03;wheel.tick();self.assertIsNone(wheel.ready_selection);wheel.display.assert_not_called()
 def test_late_reply_from_cancelled_press_cannot_show_old_selection(self):
  wheel=self.wheel()
  with patch('app.desktop_wheel.threading.Thread'),patch('app.desktop_wheel.time.monotonic') as clock:
   clock.return_value=1;wheel.tick();old=wheel.selection_id;wheel.down=lambda key:False
   clock.return_value=1.03;wheel.tick();wheel.events.put(('paths',(['old.png'],42,old)))
   clock.return_value=1.2;wheel.tick();wheel.display.assert_not_called();self.assertIsNone(wheel.ready_selection)
 def test_pose_pointer_mapping_and_final_surface_are_exact(self):
  import math
  for scale,rotation in ((.86,-12),(.96,-4),(1,0)):
   angle=math.radians(rotation);x=CENTER+83*scale*math.sin(angle);y=CENTER-83*scale*math.cos(angle)
   mapped=opening_point(x,y,scale,rotation);self.assertAlmostEqual(mapped[0],CENTER,places=4);self.assertAlmostEqual(mapped[1],CENTER-83,places=4)
  original=render(('JPG','PDF'),[0,0]);self.assertIs(opening_surface(original),original)
  first=opening_surface(original,.86,-12);self.assertNotEqual(first.tobytes(),original.tobytes())
  native=native_surface(first);self.assertEqual(native.getpixel((0,0)),(1,2,3))
 def test_hold_cancelled_when_shell_loses_focus(self):
  gesture=ShiftHold();gesture.update(True,True,1);gesture.update(True,False,1.05)
  self.assertFalse(gesture.update(True,True,2));self.assertTrue(gesture.update(True,True,2.09))

 def test_smooth_opening_and_pacing_preserve_the_frame_budget(self):
  from app.wheel_animation import opening_pose,OPEN_SCALE,OPEN_ROTATION,frame_delay
  self.assertEqual(opening_pose(0),(OPEN_SCALE,OPEN_ROTATION))
  self.assertAlmostEqual(opening_pose(1)[0],1);self.assertAlmostEqual(opening_pose(1)[1],0)
  self.assertTrue(OPEN_SCALE<opening_pose(.5)[0]<1)
  self.assertEqual(frame_delay(1,1.007),10)
  self.assertEqual(frame_delay(1,1.025),1)

if __name__=='__main__':unittest.main()
