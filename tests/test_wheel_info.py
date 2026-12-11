import tempfile,unittest
from pathlib import Path
from app.registry import ROOT
from app.wheel_info import format_size,selection_info,folder_selection_info
from app.wheel_surface import render,native_surface

class WheelInfoTests(unittest.TestCase):
 def test_sizes_are_compact_and_cover_empty_and_large_files(self):
  for value,expected in [(0,'0 B'),(1,'1 B'),(1024,'1 KB'),(1536,'1.5 KB'),(1048576,'1 MB'),(3*1024**3,'3 GB'),(None,'—')]:self.assertEqual(format_size(value),expected)
 def test_file_alias_batch_and_missing_file(self):
  with tempfile.TemporaryDirectory(dir=ROOT/'test-results') as temporary:
   root=Path(temporary);first=root/'صورة.jpeg';first.write_bytes(b'x'*1024);second=root/'image.jpg';second.write_bytes(b'x'*512)
   self.assertEqual(selection_info([first]),('JPG','1 KB'))
   self.assertEqual(selection_info([first,second]),('JPG ×2','1.5 KB'))
   self.assertEqual(selection_info([root/'missing.png']),('PNG','—'))
   self.assertEqual(selection_info([root]),('FOLDER','…'))
 def test_folder_size_is_recursive_and_cancellable_with_zip_choice(self):
  from app.wheel_model import choices
  with tempfile.TemporaryDirectory(dir=ROOT/'test-results') as temporary:
   root=Path(temporary);nested=root/'nested.png';nested.mkdir();(root/'one.txt').write_bytes(b'x'*1024);(nested/'two.jpg').write_bytes(b'x'*512)
   self.assertEqual(folder_selection_info([root]),('FOLDER','1.5 KB'))
   self.assertIsNone(folder_selection_info([root],lambda:True))
   self.assertEqual(choices([nested]),[{'tool':'archive_pack','format':'zip','label':'ZIP'}])
 def test_old_folder_reply_cannot_replace_new_selection(self):
  from app.desktop_wheel import Wheel
  from unittest.mock import Mock
  wheel=Wheel.__new__(Wheel);wheel.active=True;wheel.info_id=2;wheel.selection_info=('PNG','1 KB');wheel.draw=Mock()
  wheel.apply_info(1,('FOLDER','2 GB'));self.assertEqual(wheel.selection_info,('PNG','1 KB'));wheel.draw.assert_not_called()
  wheel.apply_info(2,('FOLDER','2 GB'));self.assertEqual(wheel.selection_info,('FOLDER','2 GB'));wheel.draw.assert_called_once()
  wheel.active=False;wheel.apply_info(2,('FOLDER','3 GB'));self.assertEqual(wheel.selection_info,('FOLDER','2 GB'))
 def test_source_info_and_logo_remain_while_hovering(self):
  for theme in ('light','dark'):
   info=('PNG','1.2 MB');idle=render(('JPG','PDF'),[0,0],theme,info=info);hover=render(('JPG','PDF'),[1,0],theme,0,info)
   self.assertEqual(idle.crop((112,110,152,163)).tobytes(),hover.crop((112,110,152,163)).tobytes())
   different=render(('JPG','PDF'),[0,0],theme,info=('JPG','25 KB'))
   self.assertNotEqual(idle.crop((98,130,166,162)).tobytes(),different.crop((98,130,166,162)).tobytes())
   self.assertEqual(native_surface(idle).getpixel((0,0)),(1,2,3))
