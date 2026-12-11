import unittest,tempfile,math
from pathlib import Path
from unittest.mock import patch
from app.wheel_model import choices,hit,wedge
from app.wheel_jobs import convert_drop
from app import settings,history,server
from PIL import Image
class WheelTests(unittest.TestCase):
 def test_image_choices_available_only(self):
  items=choices(['photo.png']);formats=[x['format'] for x in items]
  self.assertIn('jpg',formats);self.assertIn('ico',formats);self.assertIn('pdf',formats);self.assertNotIn('png',formats);self.assertEqual(len(formats),len(set(formats)))
 def test_mixed_and_unknown_rejected(self):
  self.assertEqual(choices(['x.unknown']),[]);self.assertEqual(choices(['x.png','y.pdf']),[])
 def test_same_family_batch(self):self.assertIn('pdf',[x['format'] for x in choices(['a.jpeg','b.png'])])
 def test_wheel_hit_sectors_and_cancel_zone(self):
  self.assertIsNone(hit(0,0,8));self.assertIsNone(hit(220,0,8))
  for n in [2,7,9]:
   for index in range(n):
    angle=math.radians(index*360/n-90);self.assertEqual(hit(120*math.cos(angle),120*math.sin(angle),n),index);self.assertGreater(len(wedge(index,n)),50)
 def test_native_drop_pipeline_preserves_original(self):
  root=Path(__file__).resolve().parents[1]/'test-results'
  with tempfile.TemporaryDirectory(dir=root) as folder:
   work=Path(folder);image=work/'عينة.png';Image.new('RGB',(24,30),'purple').save(image);original=image.read_bytes()
   with patch.object(settings,'CONFIG',work/'prefs.json'),patch.object(history,'DATABASE',work/'history.sqlite3'),patch.object(server,'FILES',work/'files'),patch.object(server,'JOBS',work/'jobs'):
    server.FILES.mkdir();server.JOBS.mkdir();settings.save(str(work/'saved'))
    job=convert_drop([str(image)],{'tool':'image','format':'jpg'})
    self.assertEqual(job['state'],'completed');self.assertEqual(image.read_bytes(),original);self.assertEqual(Path(job['savedPaths'][0]).name,'عينة.jpg');self.assertEqual(Path(job['savedPaths'][0]).parent,image.parent);self.assertEqual(history.entries()[0]['inputNames'],['عينة.png'])
    with Image.open(job['savedPaths'][0]) as result:self.assertEqual(result.size,(24,30))
    server.jobs.pop(job['id'],None)
 def test_invalid_choice_and_directory(self):
  with self.assertRaises(ValueError):convert_drop([],{'tool':'image','format':'jpg'})
  with self.assertRaises(ValueError):convert_drop(['.'],{'tool':'image','format':'jpg'})
  with self.assertRaises(ValueError):convert_drop(['a.png'],{'tool':'image','format':'exe'})
 @unittest.skipUnless(__import__('os').name=='nt','Windows OLE only')
 def test_ole_extracts_unicode_drop_paths(self):
  import ctypes as C,struct
  from ctypes import wintypes as W
  from app.wheel_ole import FORMATETC,STGMEDIUM,CALL,HRESULT,LPVOID,dropped_paths
  names=['C:\\samples\\عينة.png','C:\\samples\\two.jpg'];data=struct.pack('<IiiII',20,0,0,0,1)+('\0'.join(names)+'\0\0').encode('utf-16le')
  kernel=C.WinDLL('kernel32');kernel.GlobalAlloc.argtypes=[W.UINT,C.c_size_t];kernel.GlobalAlloc.restype=LPVOID;kernel.GlobalLock.argtypes=[LPVOID];kernel.GlobalLock.restype=LPVOID;kernel.GlobalUnlock.argtypes=[LPVOID]
  handle=kernel.GlobalAlloc(0x42,len(data));pointer=kernel.GlobalLock(handle);C.memmove(pointer,data,len(data));kernel.GlobalUnlock(handle)
  GET=CALL(HRESULT,LPVOID,C.POINTER(FORMATETC),C.POINTER(STGMEDIUM))
  def get(this,fmt,medium):medium.contents.tymed=1;medium.contents.handle=handle;medium.contents.release=None;return 0
  callback=GET(get);table=(LPVOID*4)(None,None,None,C.cast(callback,LPVOID));obj=C.pointer(table)
  self.assertEqual(dropped_paths(C.cast(C.byref(obj),LPVOID)),names)
if __name__=='__main__':unittest.main()
