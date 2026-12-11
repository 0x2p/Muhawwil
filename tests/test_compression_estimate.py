import tempfile,unittest
from pathlib import Path
from app import registry
from app.compression_estimate import estimate
from app.engines import inspect_file,convert,ConversionError
from app.extended import command
from PIL import Image
import numpy as np

class CompressionEstimateTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory(dir=registry.ROOT/'test-results');self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
 def meta(self,path):return inspect_file(path,path.name)|{'path':str(path),'id':path.stem}
 def photo(self,name='image',fmt='jpg'):
  path=self.root/(name+'.'+fmt);Image.fromarray(np.random.default_rng(4).integers(0,256,(300,400,3),dtype=np.uint8)).save(path,quality=98);return path
 def test_photo_estimate_contains_actual_output_and_preserves_original(self):
  source=self.photo();original=source.read_bytes();file=self.meta(source)
  for strength in [30,50,75]:
   with self.subTest(strength=strength):
    opts={'strength':strength};value=estimate([file],opts);output,_=convert([file],'compress','auto',opts,self.root/str(strength));actual=output[0].stat().st_size
    self.assertTrue(value['available']);self.assertLessEqual(value['low'],actual);self.assertGreaterEqual(value['high'],actual);self.assertEqual(value['before'],len(original));self.assertEqual(source.read_bytes(),original)
 def test_batch_totals_and_resize_use_each_actual_input(self):
  files=[self.meta(self.photo()),self.meta(self.photo('second','png'))];opts={'strength':75,'width':160}
  value=estimate(files,opts)
  self.assertEqual(value['before'],sum(file['size'] for file in files));self.assertEqual(value['low'],sum(item['low'] for item in value['items']));self.assertEqual(value['high'],sum(item['high'] for item in value['items']));self.assertLess(value['high'],value['before'])
 def test_target_is_marked_as_goal_never_a_guaranteed_estimate(self):
  file=self.meta(self.photo());value=estimate([file],{'targetBytes':1024})
  self.assertEqual(value['mode'],'target');self.assertEqual(value['high'],1024)
  small=self.root/'small.png';Image.new('RGB',(2,2),'red').save(small);value=estimate([self.meta(small)],{'targetBytes':1024});self.assertEqual(value['high'],small.stat().st_size)
 def test_png_and_text_pdf_ranges_include_real_compression(self):
  import pymupdf
  source=self.root/'text.pdf';doc=pymupdf.open();doc.new_page().insert_text((20,50),'Text stays text');doc.save(source);doc.close()
  for file in [self.meta(source),self.meta(self.photo(fmt='png'))]:
   value=estimate([file],{'strength':50});output,_=convert([file],'compress','auto',{'strength':50},self.root/file['format']);actual=output[0].stat().st_size
   self.assertLessEqual(value['low'],actual);self.assertGreaterEqual(value['high'],actual)
 def test_audio_estimate_is_based_on_duration_and_encoder_bitrate(self):
  source=self.root/'audio.wav';command([registry.FFMPEG,'-nostdin','-v','error','-f','lavfi','-i','sine=frequency=440:sample_rate=44100','-t','2','-c:a','pcm_s16le','-y',source])
  file=self.meta(source);value=estimate([file],{'strength':50});output,_=convert([file],'compress','auto',{'strength':50},self.root/'audio');actual=output[0].stat().st_size
  self.assertLessEqual(value['low'],actual);self.assertGreaterEqual(value['high'],actual)
 def test_multipage_file_is_unavailable_instead_of_inventing_savings(self):
  source=self.root/'pages.tiff';Image.new('RGB',(30,20),'red').save(source,save_all=True,append_images=[Image.new('RGB',(30,20),'blue')])
  value=estimate([self.meta(source)],{});self.assertFalse(value['available']);self.assertNotIn('low',value)
 def test_invalid_strength_is_rejected(self):
  with self.assertRaises(ConversionError):estimate([self.meta(self.photo())],{'strength':float('nan')})
