import unittest
from pathlib import Path
from unittest.mock import Mock,patch,call
from PIL import Image
from app.notice_popup import NoticePopup,render_notice,notice_position,WIDTH,BACKGROUND,PALETTES
from app.wheel_surface import native_surface

ROOT=Path(__file__).resolve().parents[1]

class NoticePopupTests(unittest.TestCase):
 def test_black_card_has_brand_wrapped_arabic_and_transparent_corners(self):
  short=render_notice(ROOT/'public/Muhawwil.ico','لا توجد صيغ تحويل متاحة لهذه الملفات.')
  long=render_notice(ROOT/'public/Muhawwil.ico','اكتمل التحويل وحُفظت النتائج في مجلد الحفظ المحدد. ملفاتك الأصلية باقية مثل ما هي.')
  self.assertEqual(short.width,WIDTH);self.assertEqual(short.height,100)
  self.assertGreater(long.height,short.height);self.assertLessEqual(long.height,136)
  self.assertEqual(short.getpixel((0,0))[3],0)
  self.assertEqual(short.getpixel((16,60))[:3],tuple(bytes.fromhex(BACKGROUND[1:])))
  self.assertTrue(any(r>140 and b>140 for r,g,b,a in short.crop((240,12,336,44)).get_flattened_data()))
  self.assertEqual(native_surface(short).getpixel((0,0)),(1,2,3))
 def test_position_respects_work_area_and_negative_monitor_origin(self):
  for work in ((0,0,1920,1040),(-1920,-1080,0,-40),(0,0,800,600)):
   x,y=notice_position(WIDTH,118,work)
   self.assertGreaterEqual(x,work[0]);self.assertGreaterEqual(y-8,work[1]);self.assertLessEqual(x+WIDTH,work[2]);self.assertLessEqual(y+118,work[3])
 def test_repeated_notifications_reuse_card_reset_timer_and_retarget_motion(self):
  root=Mock();root.after.side_effect=['first-timer','second-timer'];motion=Mock();motion.failed=False;motion.send_notice.side_effect=[1,2]
  popup=NoticePopup(root,ROOT/'public/Muhawwil.ico',lambda:motion,lambda:False);popup.window=Mock();popup.canvas=Mock();popup.hwnd=42
  with patch('app.notice_popup.settings.load',return_value={'theme':'dark'}),patch('app.notice_popup.render_notice',return_value=Image.new('RGBA',(356,100),'black')),patch('PIL.ImageTk.PhotoImage'),patch('app.notice_popup.monitor_work_area',return_value=(0,0,1920,1040)),patch('app.notice_popup.C.WinDLL'):
   popup.show('first');window=popup.window;popup.show('second')
  self.assertIs(popup.window,window);root.after_cancel.assert_called_once_with('first-timer')
  self.assertEqual(motion.send_notice.call_args_list[0].args,(True,True,False));self.assertEqual(motion.send_notice.call_args_list[1].args,(True,False,False))
  self.assertEqual(popup.expiry,'second-timer');self.assertEqual(popup.generation,2)
 def test_dismiss_only_once_and_ignores_old_animation_completion(self):
  root=Mock();motion=Mock();motion.failed=False
  popup=NoticePopup(root,'unused',lambda:motion,lambda:False);popup.window=Mock();popup.active=True;popup.expiry='timer';popup.animate=Mock()
  popup.dismiss();popup.dismiss();root.after_cancel.assert_called_once_with('timer');popup.animate.assert_called_once_with(False)
  popup.using_gsap=True;popup.generation=5;popup.apply_pose=Mock()
  motion.latest_notice_frame.return_value={'generation':4,'opacity':0,'offset':-6,'done':True};popup.poll();popup.apply_pose.assert_not_called();self.assertTrue(popup.active)
  motion.latest_notice_frame.return_value={'generation':5,'opacity':0,'offset':-6,'done':True};popup.poll();self.assertFalse(popup.active);popup.window.withdraw.assert_called_once()
 def test_reduced_motion_fallback_finishes_immediately_and_cleans_up(self):
  popup=NoticePopup(Mock(),'unused',lambda:None,lambda:True);popup.window=Mock();popup.active=True;popup.apply_pose=Mock()
  popup.animate(True);popup.apply_pose.assert_called_with(1,0)
  popup.dismiss();self.assertFalse(popup.active);popup.window.withdraw.assert_called_once()
  popup.close();self.assertIsNone(popup.window)


class NoticeThemeTests(unittest.TestCase):
 def test_both_palettes_cover_the_card_text_and_brand_without_dark_patches(self):
  message='حدّد ملف أو مجلد، ثم اضغط مطولًا على F8 لإظهار القائمة.'
  images={theme:render_notice(ROOT/'public/Muhawwil.ico',message,theme) for theme in ('dark','light')}
  self.assertEqual(images['dark'].size,images['light'].size)
  for theme,image in images.items():
   background=tuple(bytes.fromhex(PALETTES[theme]['body'][1:]))
   self.assertEqual(image.getpixel((16,60))[:3],background)
   self.assertEqual(image.getpixel((22,74))[:3],background)
   self.assertEqual(image.getpixel((0,0))[3],0)
   self.assertEqual(native_surface(image).getpixel((0,0)),(1,2,3))
   # The text region must contain readable contrasting glyphs in each palette.
   pixels=list(image.crop((20,64,336,image.height-10)).get_flattened_data())
   self.assertGreater(sum(max(abs(pixel[i]-background[i]) for i in range(3))>100 for pixel in pixels),80)
  self.assertNotEqual(images['dark'].crop((240,12,336,44)).tobytes(),images['light'].crop((240,12,336,44)).tobytes())

 def popup(self):
  root=Mock();root.after.side_effect=['first-timer','second-timer'];motion=Mock();motion.failed=False;motion.send_notice.side_effect=[1,2]
  popup=NoticePopup(root,ROOT/'public/Muhawwil.ico',lambda:motion,lambda:False)
  popup.window=Mock();popup.canvas=Mock();popup.hwnd=42
  return popup,root,motion

 def test_show_reads_the_current_saved_theme_for_every_notification(self):
  popup,root,motion=self.popup()
  with patch('app.notice_popup.settings.load',side_effect=[{'theme':'dark'},{'theme':'light'}]),patch('app.notice_popup.render_notice',return_value=Image.new('RGBA',(356,100),'white')) as renderer,patch('PIL.ImageTk.PhotoImage'),patch('app.notice_popup.monitor_work_area',return_value=(0,0,1920,1040)),patch('app.notice_popup.C.WinDLL'):
   popup.show('first');popup.show('second')
  self.assertEqual(renderer.call_args_list,[call(popup.icon,'first','dark'),call(popup.icon,'second','light')])
  self.assertEqual(popup.theme,'light')

 def test_visible_theme_change_preserves_message_expiry_and_animation(self):
  popup,root,motion=self.popup()
  with patch('app.notice_popup.settings.load',return_value={'theme':'dark'}),patch('app.notice_popup.render_notice',return_value=Image.new('RGBA',(356,100),'white')) as renderer,patch('PIL.ImageTk.PhotoImage'),patch('app.notice_popup.monitor_work_area',return_value=(0,0,1920,1040)),patch('app.notice_popup.C.WinDLL'):
   popup.show('keep this message');before=(popup.expiry,popup.token,popup.generation,popup.opacity,popup.offset)
   self.assertTrue(popup.set_theme('light'));self.assertFalse(popup.set_theme('light'))
   self.assertEqual(renderer.call_count,2);renderer.assert_called_with(popup.icon,'keep this message','light')
   self.assertEqual(before,(popup.expiry,popup.token,popup.generation,popup.opacity,popup.offset))
   self.assertEqual(root.after.call_count,1);root.after_cancel.assert_not_called();self.assertEqual(motion.send_notice.call_count,1)
   popup.hiding=True;self.assertFalse(popup.set_theme('dark'));self.assertEqual(renderer.call_count,2)
   popup.active=False;self.assertFalse(popup.set_theme('dark'))

 def test_wheel_reuses_existing_settings_refresh_without_extra_timers_or_hotkey_changes(self):
  from app.desktop_wheel import Wheel
  wheel=Wheel.__new__(Wheel);wheel.shortcut_checked=0;wheel.shortcut='Shift';wheel.notice_popup=Mock();wheel.write_status=Mock()
  with patch('app.desktop_wheel.settings.load',return_value={'wheelShortcut':'Shift','theme':'dark'}) as read:
   wheel.refresh_shortcut(1);wheel.refresh_shortcut(1.1);self.assertEqual(read.call_count,1)
   wheel.notice_popup.set_theme.assert_called_once_with('dark')
   read.return_value={'wheelShortcut':'Shift','theme':'light'};wheel.refresh_shortcut(1.6)
   wheel.notice_popup.set_theme.assert_called_with('light');self.assertEqual(read.call_count,2)
  wheel.write_status.assert_not_called();self.assertEqual(wheel.shortcut,'Shift')
