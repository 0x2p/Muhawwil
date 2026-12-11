import unittest, tempfile, json, zipfile, tarfile, io, subprocess, sys, shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from app.engines import inspect_file,convert,ConversionError,pages,clean_svg,table_rows
from app.registry import capabilities
from PIL import Image,ImageDraw
from pypdf import PdfReader,PdfWriter
import pypdfium2 as pdfium
from openpyxl import Workbook,load_workbook

class ConversionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.work=ROOT/'test-results';cls.work.mkdir(exist_ok=True)
        cls.source=cls.work/'fixtures';cls.source.mkdir(exist_ok=True)
        im=Image.new('RGBA',(320,180),(0,0,0,0));draw=ImageDraw.Draw(im);draw.rectangle((80,30,240,150),fill='#5B3EE4');im.save(cls.source/'صورة.png')
        im2=Image.new('RGB',(120,200),'#339977');im2.save(cls.source/'second.jpg')
        im.save(cls.source/'animated.gif',save_all=True,append_images=[im2.resize(im.size)],duration=150)
        (cls.source/'data.json').write_text(json.dumps({'الاسم':'مُحوّل','rows':[1,False,None,{'x':'<&>'}]},ensure_ascii=False),encoding='utf-8')
        (cls.source/'table.csv').write_text('الاسم,القيمة\n"سطر\nثان",42\nمحوّل,=1+1\n',encoding='utf-8-sig',newline='')
        (cls.source/'sub.srt').write_text('1\n00:00:01,200 --> 00:00:03,500\nمرحبًا بالعالم\n\n2\n00:00:05,000 --> 00:00:06,000\nSecond line\n',encoding='utf-8')
        (cls.source/'text.txt').write_text('مُحوّل\nنص عربي مع English 123\n<script>alert(1)</script>',encoding='utf-8')
        cls.counter=0
    def file(self,name):
        p=self.source/name;return inspect_file(p,name)|{'path':str(p)}
    def run_convert(self,tool,names,fmt,options=None):
        type(self).counter+=1; out=self.work/f'case-{type(self).counter}'
        return convert([self.file(n) for n in names],tool,fmt,options or {},out)[0]
    def pdf(self):
        result=self.run_convert('images_pdf',['صورة.png','second.jpg'],'pdf')
        path=self.source/'two.pdf';shutil.copyfile(result[0],path);return path
    def test_content_detection_over_extension(self):
        p=self.source/'disguised.txt';shutil.copyfile(self.source/'صورة.png',p)
        self.assertEqual(inspect_file(p,p.name)['format'],'png')
    def test_png_to_jpg_background_and_dimensions(self):
        p=self.run_convert('image',['صورة.png'],'jpg',{'width':160,'background':'#ffffff'})[0]
        with Image.open(p) as im:self.assertEqual(im.size,(160,90));self.assertEqual(im.format,'JPEG');self.assertTrue(all(v>245 for v in im.getpixel((0,0))))
    def test_transparency_webp_roundtrip(self):
        p=self.run_convert('image',['صورة.png'],'webp')[0]
        with Image.open(p) as im:self.assertEqual(im.mode,'RGBA');self.assertEqual(im.getpixel((0,0))[3],0)
    def test_supported_image_writers(self):
        for fmt in ['png','webp','bmp','tiff','gif','avif']:
            with self.subTest(fmt=fmt):
                p=self.run_convert('image',['صورة.png'],fmt)[0]
                with Image.open(p) as im:self.assertEqual(im.size,(320,180));im.load()
    def test_crop_rotate(self):
        p=self.run_convert('image',['صورة.png'],'png',{'crop':'square','rotation':90,'width':100})[0]
        with Image.open(p) as im:self.assertEqual(im.size,(100,100))
    def test_ico_contains_all_sizes(self):
        p=self.run_convert('icon',['صورة.png'],'ico')[0]
        with Image.open(p) as im:self.assertEqual(im.ico.sizes(),{(s,s) for s in [16,24,32,48,64,128,256]})
        dest=self.source/'source.ico';shutil.copyfile(p,dest)
        p=self.run_convert('image',['source.ico'],'png',{'iconSize':32})[0];im=Image.open(p);self.assertEqual(im.size,(32,32));im.close()
    def test_animation_warns(self):
        paths,notes=convert([self.file('animated.gif')],'image','png',{},self.work/'animation')
        self.assertTrue(notes);self.assertEqual(len(paths),1)
    def test_images_pdf_order_and_pages(self):
        p=self.pdf();doc=PdfReader(p);self.assertEqual(len(doc.pages),2)
        pdf=pdfium.PdfDocument(p);page=pdf[0];bitmap=page.render(scale=.5);im=bitmap.to_pil();im.save(self.work/'pdf-check.png');self.assertGreater(im.width,200);bitmap.close();page.close();pdf.close()
    def test_pdf_render_selected(self):
        self.pdf();p=self.run_convert('pdf_images',['two.pdf'],'png',{'pages':'2','dpi':72})[0]
        im=Image.open(p);self.assertEqual(im.size,(596,842));self.assertTrue(all(abs(a-b)<=2 for a,b in zip(im.getpixel((im.width//2,im.height//2))[:3],(51,153,119))));im.close()
    def test_pdf_reorder_rotate(self):
        self.pdf();p=self.run_convert('pdf_pages',['two.pdf'],'pdf',{'pages':'2,1','rotation':90})[0];pdf=PdfReader(p);self.assertEqual(len(pdf.pages),2);self.assertEqual(pdf.pages[0].rotation,90)
    def test_pdf_split_and_merge(self):
        self.pdf();paths=self.run_convert('pdf_split',['two.pdf'],'pdf');self.assertEqual(len(paths),2);self.assertEqual(len(PdfReader(paths[0]).pages),1)
        p=self.run_convert('pdf_merge',['two.pdf','two.pdf'],'pdf')[0];self.assertEqual(len(PdfReader(p).pages),4)
    def test_pdf_compress_readable(self):
        self.pdf();p=self.run_convert('pdf_compress',['two.pdf'],'pdf')[0];self.assertEqual(len(PdfReader(p).pages),2)
    def test_extract_images(self):
        self.pdf();paths=self.run_convert('pdf_extract',['two.pdf'],'png');self.assertEqual(len(paths),2)
    def test_extract_text_pdf(self):
        from reportlab.pdfgen.canvas import Canvas
        p=self.source/'text.pdf';c=Canvas(str(p));c.drawString(40,700,'Muhawwil readable text');c.save()
        out=self.run_convert('pdf_text',['text.pdf'],'txt')[0];self.assertIn('Muhawwil',out.read_text(encoding='utf-8'))
    def test_page_ranges(self):
        self.assertEqual(pages('3-1,2',3),[2,1,0,1])
        for s in ['0','4','1-x','1,,2','-2','1-999999']:
            with self.assertRaises(ConversionError):pages(s,3)
    def test_encrypted_pdf_rejected(self):
        p=self.source/'encrypted.pdf';w=PdfWriter();w.add_blank_page(width=50,height=50);w.encrypt('secret');w.write(p)
        with self.assertRaises(ConversionError):inspect_file(p,p.name)
    def test_table_csv_multiline_unicode(self):
        rows=table_rows(self.file('table.csv'),{});self.assertEqual(rows[1][0],'سطر\nثان')
        out=self.run_convert('table',['table.csv'],'json')[0];self.assertEqual(json.loads(out.read_text(encoding='utf-8'))[2][0],'محوّل')
    def test_table_xlsx_formula_inert(self):
        p=self.run_convert('table',['table.csv'],'xlsx')[0];wb=load_workbook(p);self.assertEqual(wb.active['B3'].data_type,'s');self.assertEqual(wb.active['B3'].value,'=1+1');wb.close()
        dest=self.source/'sheet.xlsx';shutil.copyfile(p,dest);self.assertEqual(self.file('sheet.xlsx')['sheets'],['البيانات'])
        p=self.run_convert('table',['sheet.xlsx'],'tsv')[0];self.assertIn('محوّل',p.read_text(encoding='utf-8-sig'))
    def test_nested_table_rejected(self):
        p=self.source/'nested.json';p.write_text('[{"x":{"y":2}}]')
        with self.assertRaises(ConversionError):self.run_convert('table',['nested.json'],'csv')
    def test_data_xml_preserves_types(self):
        p=self.run_convert('data',['data.json'],'xml')[0];dest=self.source/'data.xml';shutil.copyfile(p,dest)
        result=self.run_convert('data',['data.xml'],'json')[0];self.assertEqual(json.loads(result.read_text(encoding='utf-8')),json.loads((self.source/'data.json').read_text(encoding='utf-8')))
    def test_xml_external_entity_rejected(self):
        p=self.source/'evil.xml';p.write_text('<!DOCTYPE x [<!ENTITY a SYSTEM "file:///etc/passwd">]><x>&a;</x>')
        with self.assertRaises(ConversionError):inspect_file(p,p.name)
    def test_svg_external_and_script_rejected(self):
        for text in ['<svg><script>alert(1)</script></svg>','<svg><image href="http://example.org/a.png"/></svg>','<svg><use href="file:///x"/></svg>','<svg onload="alert(1)"/>']:
            with self.assertRaises(ConversionError):clean_svg(text)
    def test_svg_conversion(self):
        p=self.source/'safe.svg';p.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="100" height="60"><rect width="100" height="60" fill="#5B3EE4"/></svg>')
        out=self.run_convert('image',['safe.svg'],'png')[0];im=Image.open(out);self.assertEqual(im.size,(100,60));self.assertEqual(im.getpixel((50,30)),(91,62,228,255));im.close()
    def test_epub_roundtrip(self):
        p=self.run_convert('text_document',['text.txt'],'epub')[0];dest=self.source/'book.epub';shutil.copyfile(p,dest)
        out=self.run_convert('document_text',['book.epub'],'txt')[0];self.assertIn('نص عربي',out.read_text(encoding='utf-8'))
    def test_html_escapes_active_text(self):
        p=self.run_convert('text_document',['text.txt'],'html')[0];self.assertIn('&lt;script&gt;',p.read_text(encoding='utf-8'))
    def test_docx_text(self):
        from docx import Document
        doc=Document();doc.add_paragraph('مُحوّل مستند عربي');p=self.source/'doc.docx';doc.save(p)
        out=self.run_convert('document_text',['doc.docx'],'txt')[0];self.assertIn('مستند عربي',out.read_text(encoding='utf-8'))
    def test_zip_pack_unpack_integrity(self):
        p=self.run_convert('archive_pack',['صورة.png','text.txt'],'zip')[0];dest=self.source/'pack.zip';shutil.copyfile(p,dest)
        out=self.run_convert('archive_unpack',['pack.zip'],'zip')[0]
        with zipfile.ZipFile(out) as z:self.assertEqual(z.read('صورة.png'),(self.source/'صورة.png').read_bytes())
    def test_tar_roundtrip(self):
        p=self.run_convert('archive_pack',['text.txt'],'tar.gz')[0];dest=self.source/'pack.tar.gz';shutil.copyfile(p,dest)
        out=self.run_convert('archive_unpack',['pack.tar.gz'],'zip')[0]
        with zipfile.ZipFile(out) as z:self.assertEqual(z.read('text.txt'),(self.source/'text.txt').read_bytes())
    def test_zip_slip_rejected(self):
        p=self.source/'evil.zip'
        with zipfile.ZipFile(p,'w') as z:z.writestr('../evil.txt','bad')
        with self.assertRaises(ConversionError):inspect_file(p,p.name)
    def test_subtitles_roundtrip_and_shift(self):
        p=self.run_convert('subtitles',['sub.srt'],'vtt',{'timeShift':1.5})[0];text=p.read_text(encoding='utf-8');self.assertIn('00:00:02.700 --> 00:00:05.000',text)
        dest=self.source/'sub.vtt';shutil.copyfile(p,dest);p=self.run_convert('subtitles',['sub.vtt'],'srt')[0];self.assertIn('00:00:02,700 --> 00:00:05,000',p.read_text(encoding='utf-8'))
    def test_bad_input_rejected(self):
        p=self.source/'empty.png';p.write_bytes(b'')
        with self.assertRaises(ConversionError):inspect_file(p,p.name)
    def test_worker_end_to_end_and_bundle(self):
        work=self.work/'worker';work.mkdir(exist_ok=True);request={'files':[self.file('صورة.png'),self.file('second.jpg')],'tool':'image','format':'png','options':{'namePrefix':'اختبار'}};(work/'request.json').write_text(json.dumps(request,ensure_ascii=False),encoding='utf-8')
        p=subprocess.run([sys.executable,'-m','app.worker','convert',str(work/'request.json')],cwd=ROOT,capture_output=True,timeout=60)
        self.assertEqual(p.returncode,0,p.stderr.decode(errors='replace'));state=json.loads((work/'status.json').read_text(encoding='utf-8'));self.assertEqual(state['state'],'completed');self.assertEqual(len(state['results']),2);self.assertTrue((work/'all-results.zip').exists());self.assertTrue((work/'preview.png').exists())

if __name__=='__main__':unittest.main(verbosity=2)


