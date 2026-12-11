"""Actual encoded bytes, pixels, streams and PDF content, not guessed savings."""
import hashlib
import tempfile
import unittest
from pathlib import Path
from app import registry
from app.engines import convert,inspect_file,ConversionError
from app.extended import command,probe
from PIL import Image
import numpy as np


class CompressionTests(unittest.TestCase):
 def setUp(self):
  directory=registry.ROOT/'test-results';directory.mkdir(exist_ok=True)
  self.temp=tempfile.TemporaryDirectory(dir=directory);self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name);self.count=0
 def meta(self,path):return inspect_file(path,path.name)|{'path':str(path)}
 def compress(self,paths,opts=None):
  self.count+=1;return convert([self.meta(path) for path in paths],'compress','auto',opts or {},self.root/f'out-{self.count}')
 def photo(self,ext='jpg',name='صورة'):
  image=Image.fromarray(np.random.default_rng(13).integers(0,256,(480,640,3),dtype=np.uint8));path=self.root/(name+'.'+ext)
  image.save(path,quality=98);return path
 def clip(self,audio_only=False):
  path=self.root/('صوت.wav' if audio_only else 'فيديو.mp4')
  inputs=['-f','lavfi','-i','sine=frequency=440:sample_rate=44100']
  if not audio_only:inputs=['-f','lavfi','-i','testsrc2=size=320x240:rate=24']+inputs
  command([registry.FFMPEG,'-nostdin','-v','error']+inputs+['-t','3']+(['-c:a','pcm_s16le'] if audio_only else ['-c:v','libx264','-crf','10','-c:a','aac'])+['-threads','2','-y',path])
  return path
 def test_image_batch_names_percentage_and_original_bytes(self):
  first=self.photo();second=self.photo('png','ثانية');originals=[p.read_bytes() for p in [first,second]]
  outputs,notes=self.compress([first,second],{'strength':75})
  self.assertEqual([p.name for p in outputs],['صورة.jpg','ثانية.png'])
  self.assertEqual(len(notes),2)
  for source,result,before in zip([first,second],outputs,originals):
   self.assertEqual(source.read_bytes(),before);self.assertLess(result.stat().st_size,len(before))
   with Image.open(result) as image:self.assertEqual(image.size,(640,480))
  light=self.compress([first],{'strength':30})[0][0];strong=self.compress([first],{'strength':75})[0][0]
  self.assertLess(strong.stat().st_size,light.stat().st_size)
 def test_image_target_is_strict_and_dimensions_keep_aspect_ratio(self):
  source=self.photo();target=60*1024
  output,notes=self.compress([source],{'targetBytes':target,'width':320,'height':200})
  self.assertLessEqual(output[0].stat().st_size,target)
  with Image.open(output[0]) as image:self.assertEqual(image.size,(267,200))
  self.assertIn('توفير',notes[0])
 def test_impossible_target_has_actionable_failure(self):
  source=self.photo()
  with self.assertRaisesRegex(ConversionError,'ارفع الحجم'):
   self.compress([source],{'targetBytes':1024})
  with Image.open(source) as image:self.assertEqual(image.size,(640,480))
 def test_already_small_and_incompressible_are_byte_exact(self):
  source=self.root/'tiny.png';Image.new('RGBA',(4,4),(20,30,40,0)).save(source)
  original=source.read_bytes()
  for opts in [{'targetBytes':1024},{}]:
   output,notes=self.compress([source],opts);self.assertEqual(output[0].read_bytes(),original);self.assertIn('كما هو' if opts else 'مطابقة',notes[0])
 def test_transparent_png_stays_transparent_when_resized(self):
  source=self.root/'alpha.png';im=Image.new('RGBA',(100,60),(100,0,255,255));im.putpixel((0,0),(0,0,0,0));im.save(source)
  output,_=self.compress([source],{'width':50})
  with Image.open(output[0]) as image:
   self.assertEqual(image.size,(50,30));self.assertLess(image.convert('RGBA').getpixel((0,0))[3],255)
 def test_pdf_target_preserves_searchable_text_links_pages_and_page_size(self):
  import pymupdf
  source=self.root/'مستند.pdf';image=self.photo('png');doc=pymupdf.open()
  for _ in range(2):
   page=doc.new_page(width=600,height=800);page.insert_text((30,30),'Searchable text');page.insert_image(pymupdf.Rect(20,60,580,780),filename=str(image));page.insert_link({'kind':pymupdf.LINK_URI,'from':pymupdf.Rect(20,20,150,40),'uri':'https://example.com'})
  doc.save(source);doc.close();original=hashlib.sha256(source.read_bytes()).digest();target=120*1024
  output,_=self.compress([source],{'targetBytes':target})
  self.assertLessEqual(output[0].stat().st_size,target)
  with pymupdf.open(output[0]) as compressed:
   self.assertEqual(len(compressed),2)
   for page in compressed:
    self.assertIn('Searchable text',page.get_text());self.assertEqual(page.rect.width,600);self.assertEqual(page.rect.height,800);self.assertEqual(page.get_links()[0]['uri'],'https://example.com')
  self.assertEqual(hashlib.sha256(source.read_bytes()).digest(),original)
 def test_audio_target_and_lossless_input_output_format(self):
  source=self.clip(audio_only=True);target=40*1024
  output,notes=self.compress([source],{'targetBytes':target})
  self.assertEqual(output[0].name,'صوت.mp3');self.assertLessEqual(output[0].stat().st_size,target)
  data=probe(output[0]);self.assertAlmostEqual(float(data['format']['duration']),3,delta=.15);self.assertTrue(any(s['codec_type']=='audio' for s in data['streams']));self.assertIn('MP3',notes[0])
 def test_video_two_pass_target_preserves_audio_and_duration(self):
  source=self.clip();target=100*1024
  output,_=self.compress([source],{'targetBytes':target});self.assertLessEqual(output[0].stat().st_size,target)
  data=probe(output[0]);self.assertEqual({s['codec_type'] for s in data['streams']},{'audio','video'});self.assertAlmostEqual(float(data['format']['duration']),3,delta=.15)
 def test_mixed_batch_each_output_uses_its_own_format_and_target(self):
  first=self.photo();second=self.clip(audio_only=True);target=70*1024
  output,_=self.compress([first,second],{'targetBytes':target})
  self.assertEqual([p.suffix for p in output],['.jpg','.mp3']);self.assertTrue(all(p.stat().st_size<=target for p in output))
 def test_invalid_options_rejected_and_target_not_advertised_as_conversion(self):
  source=self.photo()
  for opts in [{'targetBytes':float('nan')},{'strength':91},{'targetBytes':10},{'width':9000}]:
   with self.subTest(opts=opts),self.assertRaises(ConversionError):self.compress([source],opts)
  from app.wheel_model import choices
  self.assertFalse(any(item['format']=='auto' for item in choices(['test.png'])))
 def test_other_image_encoders_and_animated_gif_keep_content(self):
  for fmt in ['webp','avif','heic','tiff','bmp']:
   with self.subTest(fmt=fmt):
    source=self.photo(fmt);output,_=self.compress([source],{'width':160,'strength':75})
    with Image.open(output[0]) as image:self.assertEqual(image.size,(160,120))
    self.assertEqual(self.meta(output[0])['format'],'png' if fmt=='bmp' else fmt)
  source=self.root/'animation.gif';frames=[Image.new('RGB',(80,60),color) for color in ['red','blue','green']]
  frames[0].save(source,save_all=True,append_images=frames[1:],duration=500,loop=0)
  output,_=self.compress([source]);data=probe(output[0]);self.assertGreater(float(data['format']['duration']),1)
 def test_same_names_and_unreachable_media_target(self):
  first=self.photo();sub=self.root/'another';sub.mkdir();second=sub/first.name;second.write_bytes(first.read_bytes())
  output,_=self.compress([first,second]);self.assertEqual([path.name for path in output],['صورة.jpg','صورة-2.jpg'])
  source=self.clip(audio_only=True)
  with self.assertRaisesRegex(ConversionError,'ارفع الحجم'):self.compress([source],{'targetBytes':1024})


if __name__=='__main__':unittest.main()
