import math,queue,unittest
from unittest.mock import Mock,patch
from app.desktop_wheel import Wheel,MOUSE_BUTTONS
from app.wheel_surface import CENTER
from app.wheel_gesture import ShiftHold

class WheelDismissTests(unittest.TestCase):
 def wheel(self):
  wheel=Wheel.__new__(Wheel);wheel.active=True;wheel.mode='select';wheel.x=-500;wheel.y=80;wheel.items=[{}]*6;wheel.open_scale=1;wheel.open_rotation=0
  wheel.dismiss_buttons=(False,)*len(MOUSE_BUTTONS);wheel.pressed=set();wheel.down=lambda key:key in wheel.pressed
  def hide():wheel.active=False;wheel.dismiss_buttons=None
  wheel.hide=Mock(side_effect=hide)
  return wheel
 def test_left_right_middle_and_side_clicks_outside_close_wheel(self):
  for key in MOUSE_BUTTONS:
   wheel=self.wheel();wheel.pressed.add(key);wheel.dismiss_outside_click((20,30));wheel.hide.assert_called_once()
 def test_inside_click_preserves_sector_selection_until_release(self):
  wheel=self.wheel();wheel.pressed.add(1)
  wheel.dismiss_outside_click((wheel.x+CENTER,wheel.y+CENTER-83));wheel.hide.assert_not_called()
  self.assertEqual(wheel.choice_at(CENTER,CENTER-83),0)
 def test_transparent_corner_dismisses_even_inside_window_rectangle(self):
  wheel=self.wheel();wheel.pressed.add(1);wheel.dismiss_outside_click((wheel.x+2,wheel.y+2));wheel.hide.assert_called_once()
 def test_hovering_outside_or_releasing_shortcut_does_not_dismiss(self):
  wheel=self.wheel();wheel.dismiss_outside_click((20,30));wheel.hide.assert_not_called()
 def test_button_already_held_on_open_does_not_dismiss(self):
  wheel=self.wheel();wheel.pressed.add(2);wheel.dismiss_buttons=(False,True,False,False,False)
  wheel.dismiss_outside_click((20,30));wheel.hide.assert_not_called()
  wheel.pressed.clear();wheel.dismiss_outside_click((20,30));wheel.hide.assert_not_called()
  wheel.pressed.add(2);wheel.dismiss_outside_click((20,30));wheel.hide.assert_called_once()
 def test_no_button_reads_when_hidden_or_dragging(self):
  for active,mode in [(False,'select'),(True,'drag')]:
   wheel=self.wheel();wheel.active=active;wheel.mode=mode;wheel.down=Mock();wheel.dismiss_outside_click((20,30));wheel.down.assert_not_called();wheel.hide.assert_not_called()
 def test_opening_transform_matches_visible_wheel_boundary(self):
  wheel=self.wheel();wheel.open_scale=.96;wheel.open_rotation=-2;wheel.pressed.add(1)
  angle=math.radians(-2)
  wheel.dismiss_outside_click((wheel.x+CENTER+121*.96*math.cos(angle),wheel.y+CENTER+121*.96*math.sin(angle)));wheel.hide.assert_not_called()
  wheel.pressed.clear();wheel.dismiss_outside_click((0,0));wheel.pressed.add(1)
  wheel.dismiss_outside_click((wheel.x+CENTER+127*.96,wheel.y+CENTER));wheel.hide.assert_called_once()
 def test_real_tick_dismisses_without_starting_a_conversion_or_reopening(self):
  wheel=self.wheel();wheel.closing=False;wheel.busy=False;wheel.seeking=False;wheel.ready_selection=None;wheel.selection_id=0;wheel.tray=Mock();wheel.shortcut='Shift';wheel.refresh_shortcut=Mock()
  wheel.gesture=ShiftHold();wheel.gesture.fired=True;wheel.events=queue.Queue();wheel.root=Mock();wheel.user=Mock();wheel.user.GetForegroundWindow.return_value=42
  wheel.user.GetClassNameW.side_effect=lambda hwnd,buffer,length:setattr(buffer,'value','Progman')
  wheel.position=Mock(return_value=(20,30));wheel.display=Mock();wheel.drop=Mock();wheel.pressed.update([1,0x10])
  wheel.tick();wheel.hide.assert_called_once();wheel.drop.assert_not_called();wheel.tick();wheel.display.assert_not_called();self.assertTrue(wheel.gesture.fired)

if __name__=='__main__':unittest.main()
