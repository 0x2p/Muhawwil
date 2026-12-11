"""Real format round trips for the expanded offline conversion engines."""
import json,subprocess,tempfile,unittest,zipfile,gzip,tarfile
from pathlib import Path
from app import registry
from app.engines import inspect_file,convert,ConversionError
from app.extended import write_docx,office,probe
from PIL import Image
from reportlab.pdfgen.canvas import Canvas

class ExtendedConversions(unittest.TestCase):
 def setUp(self):
  folder=registry.ROOT/'test-results';folder.mkdir(exist_ok=True)
  self.temp=tempfile.TemporaryDirectory(dir=folder,ignore_cleanup_errors=True);self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name);self.number=0
 def meta(self,path):return inspect_file(path,path.name)|{'path':str(path)}
 def run_conversion(self,path,tool,fmt,options=None):
  self.number+=1;return convert([self.meta(path)],tool,fmt,options or {},self.root/('out-'+str(self.number)))[0]
 def test_all_image_outputs_are_real_and_svg_is_input_only(self):
  path=self.root/'صورة.png';Image.new('RGBA',(40,30),'purple').save(path)
  for fmt in ['jpg','png','webp','heic','tiff','avif','bmp']:
   with self.subTest(fmt=fmt):
    output=self.run_conversion(path,'image',fmt)[0]
    self.assertEqual(output.name,'صورة.'+fmt);self.assertEqual(self.meta(output)['format'],fmt)
    self.assertEqual(self.run_conversion(output,'image','png')[0].suffix,'.png')
  self.assertFalse(any('svg' in tool['outputs'] for tool in registry.capabilities()))
 def test_pdf_document_outputs(self):
  source=self.root/'document.pdf';canvas=Canvas(str(source));canvas.drawString(72,750,'Hello conversion');canvas.drawString(72,720,'First second');canvas.showPage();canvas.drawString(72,750,'Second page');canvas.save()
  for fmt in ['docx','pptx','xlsx']:
   with self.subTest(fmt=fmt):
    output=self.run_conversion(source,'pdf_document',fmt)[0];self.assertEqual(self.meta(output)['format'],fmt)
  for fmt in ['txt','md','epub']:
   with self.subTest(fmt=fmt):
    output=self.run_conversion(source,'pdf_text',fmt)[0];self.assertEqual(self.meta(output)['format'],fmt)
  from pptx import Presentation
  presentation=self.run_conversion(source,'pdf_document','pptx',{'pages':'2'})[0];self.assertEqual(len(Presentation(presentation).slides),1)
 def test_documents_and_text_inputs(self):
  source=self.root/'مستند.docx';write_docx('Hello conversion\nمرحبا بالعالم',source)
  for fmt in ['pdf','docx','md','txt','epub','html']:
   with self.subTest(fmt=fmt):
    output=self.run_conversion(source,'document_convert',fmt)[0];self.assertEqual(self.meta(output)['format'],fmt)
  for name,content in [('notes.md','# Heading\n\nHello'),('notes.txt','Hello world'),('notes.rtf','{\\rtf1\\ansi Hello RTF}'),('note.textClipping','Hello clipping')]:
   with self.subTest(source=name):
    path=self.root/name;path.write_text(content,encoding='utf-8');output=self.run_conversion(path,'document_convert','docx')[0];self.assertEqual(self.meta(output)['format'],'docx')
  book=self.run_conversion(source,'document_convert','epub')[0];self.assertEqual(self.meta(self.run_conversion(book,'document_convert','docx')[0])['format'],'docx')
  rtfd=self.root/'bundle.rtfd'
  with zipfile.ZipFile(rtfd,'w') as archive:archive.writestr('TXT.rtf','{\\rtf1\\ansi Hello bundle}')
  self.assertEqual(self.meta(rtfd)['format'],'rtfd');self.assertIn('Hello bundle',self.run_conversion(rtfd,'document_convert','txt')[0].read_text())
 def test_slides_and_legacy_ppt_input(self):
  from pptx import Presentation
  source=self.root/'slides.pptx';presentation=Presentation();slide=presentation.slides.add_slide(presentation.slide_layouts[6]);presentation.save(source)
  for fmt in ['pdf','jpg','png']:
   with self.subTest(fmt=fmt):self.assertEqual(self.meta(self.run_conversion(source,'slides',fmt)[0])['format'],fmt)
  scratch=self.root/'work';scratch.mkdir();legacy=office(self.meta(source),'ppt',scratch)
  self.assertEqual(self.meta(legacy)['format'],'ppt');self.assertEqual(self.meta(self.run_conversion(legacy,'slides','pdf')[0])['format'],'pdf')
 def test_spreadsheets_preserve_values_and_support_legacy_input(self):
  from openpyxl import Workbook
  source=self.root/'book.xlsx';book=Workbook();book.active.append(['Name','Value']);book.active.append(['Test',42]);other=book.create_sheet('Second');other.append(['Selected',12]);book.save(source)
  for fmt in ['xlsx','ods','csv','tsv','pdf']:
   with self.subTest(fmt=fmt):self.assertEqual(self.meta(self.run_conversion(source,'spreadsheet',fmt)[0])['format'],fmt)
  selected=self.run_conversion(source,'spreadsheet','csv',{'sheet':'Second'})[0];self.assertIn('Selected',selected.read_text(encoding='utf-8-sig'));self.assertNotIn('Name',selected.read_text(encoding='utf-8-sig'))
  scratch=self.root/'work';scratch.mkdir();legacy=office(self.meta(source),'xls',scratch)
  self.assertEqual(self.meta(legacy)['format'],'xls');self.assertEqual(self.meta(self.run_conversion(legacy,'spreadsheet','xlsx')[0])['format'],'xlsx')
 def test_audio_and_video_outputs_have_valid_streams(self):
  source=self.root/'clip.mp4'
  subprocess.run([registry.FFMPEG,'-nostdin','-v','error','-f','lavfi','-i','testsrc=size=64x48:rate=10','-f','lavfi','-i','sine=frequency=440:sample_rate=44100','-t','0.4','-pix_fmt','yuv420p','-c:v','libx264','-c:a','aac','-y',str(source)],check=True)
  for fmt in ['mp4','mov','mkv','webm','avi','wmv','gif','mp3']:
   with self.subTest(fmt=fmt):
    output=self.run_conversion(source,'media_video',fmt)[0];self.assertGreater(output.stat().st_size,0);self.assertEqual(self.meta(output)['format'],fmt)
  audio=self.run_conversion(source,'media_video','mp3')[0]
  for fmt in ['mp3','m4a','wav','flac','ogg','opus','aiff','wma']:
   with self.subTest(audio=fmt):
    output=self.run_conversion(audio,'media_audio',fmt)[0];self.assertEqual(self.meta(output)['format'],fmt);self.assertTrue(any(stream['codec_type']=='audio' for stream in probe(output)['streams']))
 def test_archive_targets_round_trip_and_subtitle_transcript(self):
  source=self.root/'text.txt';source.write_text('content',encoding='utf-8')
  for fmt in ['zip','tar','tar.gz','gz']:
   with self.subTest(fmt=fmt):
    output=self.run_conversion(source,'archive_pack',fmt)[0];repacked=self.run_conversion(output,'archive_unpack','zip')[0]
    with zipfile.ZipFile(repacked) as archive:self.assertEqual(archive.read(archive.namelist()[0]),b'content')
  source=self.root/'captions.srt';source.write_text('1\n00:00:01,000 --> 00:00:02,000\nHello captions\n',encoding='utf-8')
  self.assertEqual(self.run_conversion(source,'subtitles','txt')[0].read_text().strip(),'Hello captions')

 def test_original_pages_and_rar_input_fixtures(self):
  fixture=registry.ROOT/'tests/fixtures'
  pages=fixture/'Pages_5.pages';self.assertEqual(self.meta(pages)['format'],'pages')
  output=self.run_conversion(pages,'document_convert','docx')[0];self.assertEqual(self.meta(output)['format'],'docx')
  archive=self.run_conversion(fixture/'sample.rar','archive_unpack','zip')[0]
  with zipfile.ZipFile(archive) as data:self.assertTrue(data.namelist());self.assertTrue(any(data.read(name) for name in data.namelist() if not name.endswith('/')))
 def test_unsupported_export_and_external_document_content_are_not_advertised(self):
  self.assertFalse(any('pages' in item['outputs'] or 'rtfd' in item['outputs'] or 'xls' in item['outputs'] or 'ppt' in item['outputs'] for item in registry.capabilities()))
  source=self.root/'external.docx';write_docx('safe',source)
  with zipfile.ZipFile(source,'a') as archive:archive.writestr('word/_rels/external.rels','<Relationships><Relationship TargetMode="External" Type="image" Target="https://example.com/test.png"/></Relationships>')
  with self.assertRaises(ConversionError):self.run_conversion(source,'document_convert','pdf')

 def test_html_export_keeps_embedded_images_self_contained(self):
  from docx import Document
  image=self.root/'picture.png';Image.new('RGB',(20,20),'purple').save(image)
  source=self.root/'illustrated.docx';document=Document();document.add_paragraph('Image document');document.add_picture(str(image));document.save(source)
  output=self.run_conversion(source,'document_convert','html')[0]
  from bs4 import BeautifulSoup
  images=BeautifulSoup(output.read_text(encoding='utf-8'),'html.parser').find_all('img')
  self.assertTrue(images);self.assertTrue(all(image.get('src','').startswith('data:image/') for image in images))
