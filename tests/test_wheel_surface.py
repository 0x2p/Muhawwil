import math
import unittest
from app.wheel_surface import CENTER,SIZE,render,hit_test,PALETTES,native_surface

class WheelSurfaceTests(unittest.TestCase):
 def test_painted_sectors_are_clickable_for_different_file_families(self):
  for count in (1,2,3,8,10):
   for index in range(count):
    angle=math.radians(index*360/count-90)
    self.assertEqual(hit_test(CENTER+83*math.cos(angle),CENTER+83*math.sin(angle),count),index)

 def test_gaps_centre_and_rim_cannot_start_conversion(self):
  for point in ((CENTER,CENTER),(CENTER,153),(CENTER,12),(-1,20),(SIZE,20)):
   self.assertIsNone(hit_test(*point,8))
  for index in range(8):
   angle=math.radians((index+.5)*45-90)
   self.assertIsNone(hit_test(CENTER+83*math.cos(angle),CENTER+83*math.sin(angle),8))

 def test_both_themes_render_transparency_and_actual_selected_format(self):
  labels=('JPG','WEBP','BMP','TIFF','GIF','AVIF','ICO','PDF')
  for theme in ('light','dark'):
   idle=render(labels,[0]*8,theme)
   selected=render(labels,[1]+[0]*7,theme,0)
   self.assertEqual(selected.size,(264,264));self.assertEqual(selected.mode,'RGBA')
   self.assertEqual(selected.getpixel((0,0))[3],0)
   self.assertNotEqual(idle.getpixel((132,30)),selected.getpixel((132,30)))
   self.assertEqual(selected.getpixel((132,30))[:3],tuple(bytes.fromhex(PALETTES[theme]['selection'][1:])))

 def test_retargeted_frame_does_not_mutate_cached_idle_surface(self):
  labels=('JPG','WEBP','PDF')
  idle=render(labels,[0]*3).tobytes()
  render(labels,[.8,.2,0],selected=0)
  self.assertEqual(render(labels,[0]*3).tobytes(),idle)

 def test_windows_surface_has_exact_key_outside_and_no_blended_black_halo(self):
  from PIL import Image
  labels=('JPG','WEBP','PDF')
  for theme in ('light','dark'):
   source=render(labels,[.4,.6,0],theme,1);native=native_surface(source)
   self.assertEqual(native.mode,'RGB')
   for rgba,rgb in zip(source.get_flattened_data(),native.get_flattened_data()):
    self.assertEqual(rgb,(1,2,3) if rgba[3]<128 else rgba[:3])
   self.assertEqual(native.getpixel((0,0)),(1,2,3))
  image=Image.new('RGBA',(4,1));image.putdata([(255,255,255,1),(220,220,224,127),(210,210,214,128),(40,40,44,255)])
  self.assertEqual(list(native_surface(image).get_flattened_data()),[(1,2,3),(1,2,3),(210,210,214),(40,40,44)])

if __name__=='__main__':unittest.main()
