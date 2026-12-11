"""Local multimedia, Office, PDF and archive conversion adapters."""
from pathlib import Path
from io import BytesIO
import gzip,html,json,os,plistlib,re,shutil,struct,subprocess,tarfile,tempfile,zipfile
from . import registry

def command(args,timeout=150):
 from .engines import ConversionError
 try:
  return subprocess.run(list(map(str,args)),check=True,capture_output=True,timeout=timeout,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
 except subprocess.TimeoutExpired:raise ConversionError('استغرق التحويل وقتًا طويلًا. قلّل عدد الملفات أو حجمها.')
 except subprocess.CalledProcessError:raise ConversionError('تعذّر تحويل الملف بهذه الصيغة. تأكد من سلامته والمحتوى الموجود فيه.')

def probe(path):
 from .engines import ConversionError
 executable=Path(registry.FFMPEG).with_name('ffprobe.exe')
 data=json.loads(command([executable,'-v','error','-protocol_whitelist','file,pipe','-show_streams','-show_format','-of','json',path],30).stdout)
 names=set(data.get('format',{}).get('format_name','').split(','))
 if not names.intersection({'mov','mp4','m4a','matroska','webm','avi','asf','gif','mp3','wav','flac','ogg','aiff','aac'}):raise ConversionError('حاوية الصوت أو الفيديو غير مدعومة.')
 return data

def media(file,fmt,opts,target):
 from .engines import ConversionError,number
 data=probe(file['path']);streams=data.get('streams',[])
 audio={'mp3':('libmp3lame','mp3'),'m4a':('aac','ipod'),'wav':('pcm_s16le','wav'),'flac':('flac','flac'),'ogg':('libvorbis','ogg'),'opus':('libopus','opus'),'aiff':('pcm_s16be','aiff'),'wma':('wmav2','asf')}
 args=[registry.FFMPEG,'-nostdin','-v','error','-protocol_whitelist','file,pipe','-i',file['path']]
 start=number(opts,'start',0,0,86400)
 if start:args+=['-ss',start]
 if opts.get('duration') not in ('',None):args+=['-t',number(opts,'duration',60,.1,86400)]
 if fmt in audio:
  if not any(stream.get('codec_type')=='audio' for stream in streams):raise ConversionError('الملف ما فيه مسار صوتي يمكن تحويله.')
  codec,mux=audio[fmt];args+=['-map','0:a:0','-vn','-c:a',codec]
  if fmt in {'mp3','m4a','ogg','opus','wma'}:args+=['-b:a',str(int(number(opts,'bitrate',192,32,320)))+'k']
  if fmt=='wma':args+=['-ar','44100','-ac','2']
  args+=['-f',mux]
 else:
  if not any(stream.get('codec_type')=='video' for stream in streams):raise ConversionError('اختر ملفًا يحتوي على فيديو.')
  args+=['-map','0:v:0','-map','0:a:0?']
  if fmt=='gif':
   args+=['-an','-vf','fps=12,scale=min(720\\,iw):-2:flags=lanczos','-loop','0']
  else:
   codec,sound,mux={'mp4':('libx264','aac','mp4'),'mov':('libx264','aac','mov'),'mkv':('libx264','aac','matroska'),'webm':('libvpx-vp9','libopus','webm'),'avi':('mpeg4','libmp3lame','avi'),'wmv':('wmv2','wmav2','asf')}[fmt]
   args+=['-c:v',codec,'-c:a',sound,'-vf','scale=trunc(iw/2)*2:trunc(ih/2)*2','-pix_fmt','yuv420p']
   if codec=='libx264':args+=['-preset','fast','-crf','22']
   if fmt in {'mp4','mov'}:args+=['-movflags','+faststart']
   if fmt=='wmv':args+=['-ar','44100','-ac','2']
   args+=['-f',mux]
 command(args+['-threads','2','-y',target],600)

def safe_office(file):
 from .engines import ConversionError,check_archive,xml_root
 path=Path(file['path'])
 if zipfile.is_zipfile(path):
  with zipfile.ZipFile(path) as archive:
   check_archive(archive)
   for name in archive.namelist():
    if name.endswith('.rels'):
     root=xml_root(archive.read(name).decode('utf-8'))
     if any(item.get('TargetMode')=='External' and not item.get('Type','').endswith('/hyperlink') for item in root):raise ConversionError('المستند يحتوي ارتباطات خارجية. احفظ نسخة بمحتوى مضمّن ثم حاول ثانية.')

def office(file,fmt,work):
 from .engines import ConversionError,safe_name
 if not registry.OFFICE:raise ConversionError('محرك المستندات غير مثبت. شغّل tools/install_engines.py.')
 safe_office(file)
 folder=Path(tempfile.mkdtemp(prefix='office-',dir=work));source=folder/safe_name(file['name']);shutil.copyfile(file['path'],source)
 profile=Path(work)/'office-profile';profile.mkdir(exist_ok=True)
 (profile/'user').mkdir(exist_ok=True)
 (profile/'user/registrymodifications.xcu').write_text('<?xml version="1.0"?><oor:items xmlns:oor="http://openoffice.org/2001/registry"><item oor:path="/org.openoffice.Office.Common/Security/Scripting"><prop oor:name="MacroSecurityLevel" oor:op="fuse"><value>3</value></prop></item></oor:items>',encoding='utf-8')
 output=folder/'converted';output.mkdir()
 filter={'docx':'docx:Office Open XML Text','txt':'txt:Text (encoded):UTF8','html':'html:HTML (StarWriter)','epub':'epub:EPUB','xlsx':'xlsx:Calc MS Excel 2007 XML','ods':'ods:calc8','csv':'csv:Text - txt - csv (StarCalc):44,34,76','tsv':'csv:Text - txt - csv (StarCalc):9,34,76'}.get(fmt,fmt)
 executable=Path(registry.OFFICE);console=executable.with_suffix('.com');executable=console if console.exists() else executable
 command([executable,'-env:UserInstallation='+profile.resolve().as_uri(),'--headless','--norestore','--nodefault','--nofirststartwizard','--convert-to',filter,'--outdir',output,source],120)
 produced=list(output.glob('*'))
 suffix='csv' if fmt=='tsv' else fmt
 candidates=[p for p in produced if p.is_file() and p.suffix.lower()=='.'+suffix]
 if len(candidates)!=1 or not candidates[0].stat().st_size:raise ConversionError('محرك المستندات ما قدر يحوّل هذا الملف. تأكد من صيغته.')
 return candidates[0]

def clipping_text(path):
 from .engines import ConversionError,read_text
 data=Path(path).read_bytes()
 if len(data)>8*1024*1024:raise ConversionError('قصاصة النص أكبر من الحد المسموح.')
 try:
  obj=plistlib.loads(data)
  if isinstance(obj,str):return obj
  if isinstance(obj,dict):
   for key in ('text','Text','public.utf8-plain-text'):
    if isinstance(obj.get(key),str):return obj[key]
 except Exception:pass
 if data[:4]==b'\x00\x05\x16\x07':
  count=struct.unpack_from('>H',data,24)[0]
  for index in range(count):
   kind,offset,length=struct.unpack_from('>III',data,26+12*index)
   if kind==2:data=data[offset:offset+length];break
 try:
  data_offset,map_offset,data_length,map_length=struct.unpack_from('>IIII',data)
  if map_offset+map_length>len(data) or map_offset<16:raise ValueError()
  types=map_offset+struct.unpack_from('>H',data,map_offset+24)[0]
  count=struct.unpack_from('>H',data,types)[0]+1
  for n in range(min(count,1000)):
   kind,resources,ref=struct.unpack_from('>4sHH',data,types+2+n*8)
   if kind not in (b'utxt',b'TEXT'):continue
   reference=types+ref;offset=int.from_bytes(data[reference+5:reference+8],'big')+data_offset
   length=struct.unpack_from('>I',data,offset)[0];text=data[offset+4:offset+4+length]
   return text.decode('utf-16-be' if kind==b'utxt' else 'mac_roman')
 except (ValueError,struct.error,UnicodeError):pass
 try:return read_text(path)
 except ConversionError:raise ConversionError('قصاصة النص تحتاج بياناتها الأصلية من Mac. صدّرها إلى TXT ثم حاول ثانية.')

def text_for(file,work):
 from .engines import extract_document,read_text,check_archive,ConversionError
 fmt=file['format']
 if fmt=='rtf':
  from striprtf.striprtf import rtf_to_text
  return rtf_to_text(read_text(file['path']),errors='replace')
 if fmt=='rtfd':
  from striprtf.striprtf import rtf_to_text
  with zipfile.ZipFile(file['path']) as archive:
   check_archive(archive);name=next((name for name in archive.namelist() if name.lower().endswith('.rtf')),None)
   if not name:raise ConversionError('حزمة RTFD ما فيها مستند RTF.')
   return rtf_to_text(archive.read(name).decode('utf-8',errors='replace'),errors='replace')
 if fmt=='textclipping':return clipping_text(file['path'])
 if fmt=='pages':return office(file,'txt',work).read_text(encoding='utf-8-sig')
 return extract_document(file)

def write_docx(text,target):
 from docx import Document
 from docx.oxml import OxmlElement
 from docx.oxml.ns import qn
 document=Document();document.styles['Normal'].font.name='Arial'
 for line in text.splitlines():
  paragraph=document.add_paragraph(line)
  if re.search('[\u0600-\u06ff]',line):
   bidi=OxmlElement('w:bidi');bidi.set(qn('w:val'),'1');paragraph._p.get_or_add_pPr().append(bidi)
 document.save(target)

def safe_html(text):
 from bs4 import BeautifulSoup
 soup=BeautifulSoup(text,'html.parser')
 for element in soup.find_all(['script','style','iframe','object','embed','link','base']):element.decompose()
 for element in soup.find_all(True):
  for name,value in list(element.attrs.items()):
   if name.lower().startswith('on') or name.lower() in ('srcset','data') or name=='src' and not str(value).startswith('data:image/') or name=='style' and re.search('url|expression',str(value),re.I):del element.attrs[name]
 return str(soup)

def epub(text,title,target):
 from ebooklib import epub as book_api
 book=book_api.EpubBook();book.set_identifier('muhawwil-'+__import__('secrets').token_hex(8));book.set_title(title);book.set_language('ar')
 chapter=book_api.EpubHtml(title=title,file_name='chapter.xhtml',lang='ar');chapter.content='<h1>'+html.escape(title)+'</h1>'+''.join('<p>'+html.escape(line)+'</p>' for line in text.splitlines())
 book.add_item(chapter);book.toc=(chapter,);book.add_item(book_api.EpubNcx());book.add_item(book_api.EpubNav());book.spine=['nav',chapter];book_api.write_epub(str(target),book)

def document(file,fmt,opts,work,target,notes):
 from .engines import read_text
 source=file
 if file['format']==fmt:shutil.copyfile(file['path'],target);return
 text_formats={'txt','md','rtf','rtfd','textclipping','epub'}
 if file['format'] in text_formats:
  if file['format']=='md':
   import markdown
   generated=work/'input-markdown.html';generated.write_text('<html><head><meta charset="utf-8"/></head><body>'+safe_html(markdown.markdown(read_text(file['path']),extensions=['tables','fenced_code']))+'</body></html>',encoding='utf-8')
   source={'path':str(generated),'name':Path(file['name']).stem+'.html','format':'html'}
  else:
   text=text_for(file,work)
   if fmt=='txt':Path(target).write_text(text,encoding='utf-8');return
   if fmt=='epub':epub(text,Path(file['name']).stem,target);return
   generated=work/'input-text.docx';write_docx(text,generated);source={'path':str(generated),'name':Path(file['name']).stem+'.docx','format':'docx'}
   if file['format'] in {'rtfd','epub'}:notes.append('اُستخرج النص من الكتاب أو حزمة RTFD؛ قد لا تنتقل الصور والتنسيقات المركّبة.')
 if source['format']=='html':
  generated=work/'safe-input.html';generated.write_text(safe_html(read_text(source['path'])),encoding='utf-8');source=source|{'path':str(generated)}
 if fmt=='md':
  import html2text
  html_file=office(source,'html',work);converter=html2text.HTML2Text();converter.body_width=0;converter.ignore_images=True
  Path(target).write_text(converter.handle(html_file.read_text(encoding='utf-8-sig')),encoding='utf-8');notes.append('Markdown يحفظ النص والجداول؛ الصور المضمّنة لا تنتقل.');return
 produced=office(source,fmt,work)
 if fmt=='html':
  from bs4 import BeautifulSoup
  import base64,mimetypes
  soup=BeautifulSoup(produced.read_text(encoding='utf-8-sig'),'html.parser')
  for image in soup.find_all('img'):
   src=image.get('src','');asset=(produced.parent/src).resolve()
   if asset.is_relative_to(produced.parent.resolve()) and asset.is_file() and asset.stat().st_size<=64*1024*1024:
    image['src']='data:'+(mimetypes.guess_type(asset.name)[0] or 'image/png')+';base64,'+base64.b64encode(asset.read_bytes()).decode('ascii')
   elif not src.startswith('data:image/'):image.decompose()
  Path(target).write_text(str(soup),encoding='utf-8')
 else:shutil.copyfile(produced,target)

def pdf(file,fmt,opts,work,target,notes,progress):
 from .engines import pages,ConversionError,number
 from pypdf import PdfReader
 count=len(PdfReader(file['path']).pages);selected=pages(opts.get('pages'),count)
 if fmt=='docx':
  from pdf2docx import Converter
  converter=Converter(file['path'])
  try:converter.convert(str(target),pages=selected,multi_processing=False)
  finally:converter.close()
  notes.append('تنسيق Word قابل للتحرير؛ قد يختلف عن PDF في الجداول والخطوط المعقّدة.')
 elif fmt=='pptx':
  import pypdfium2 as pdfium
  from pptx import Presentation
  from pptx.util import Inches
  doc=pdfium.PdfDocument(file['path']);presentation=Presentation()
  try:
   page=doc[selected[0]];width,height=page.get_size();page.close();presentation.slide_width=Inches(width/72);presentation.slide_height=Inches(height/72)
   for n,index in enumerate(selected):
    page=doc[index];w,h=page.get_size();dpi=number(opts,'dpi',150,72,300)
    if w*h*(dpi/72)**2>40000000:raise ConversionError('أبعاد الصفحة كبيرة لهذه الدقة. اختر دقة أقل.')
    bitmap=page.render(scale=dpi/72);image=work/f'pdf-slide-{n}.png';bitmap.to_pil().save(image);bitmap.close();page.close()
    slide=presentation.slides.add_slide(presentation.slide_layouts[6]);slide.shapes.add_picture(str(image),0,0,width=presentation.slide_width,height=presentation.slide_height);progress((n+1)/len(selected)*85)
   presentation.save(target)
  finally:doc.close()
  notes.append('كل صفحة شريحة بصورة تحافظ على شكلها؛ نص الشرائح غير قابل للتحرير.')
 elif fmt=='xlsx':
  import pdfplumber
  from openpyxl import Workbook
  book=Workbook();book.remove(book.active);found=False
  with pdfplumber.open(file['path']) as doc:
   for index in selected:
    sheet=book.create_sheet('Page '+str(index+1));tables=doc.pages[index].extract_tables()
    rows=[]
    for table in tables:rows.extend(table);rows.append([]);found=True
    if not rows:rows=[[line] for line in (doc.pages[index].extract_text() or '').splitlines()]
    for row in rows:
     sheet.append([str(value or '') for value in row])
     for cell in sheet[sheet.max_row]:cell.data_type='s'
  book.save(target)
  notes.append('اُستخرجت الجداول إلى أوراق Excel؛ الصفحات دون جداول تظهر كنص، وPDF المصوّر يحتاج OCR.')

def members(file):
 from .engines import safe_member,check_archive,ConversionError,MAX_EXPANDED
 path=Path(file['path']);result=[];total=0
 def add(name,stream,size,directory=False):
  nonlocal total
  safe_member(name);total+=size
  if len(result)>=1000 or size>64*1024*1024 or total>MAX_EXPANDED:raise ConversionError('الأرشيف يتجاوز حدود الفك المسموح.')
  data=b'' if directory else stream.read(size+1)
  if len(data)!=size:raise ConversionError('حجم عنصر الأرشيف غير صالح.')
  result.append((name,data,directory))
 if file['format']=='zip':
  with zipfile.ZipFile(path) as archive:
   check_archive(archive)
   for entry in archive.infolist():
    if entry.is_dir():add(entry.filename,None,0,True)
    else:
     with archive.open(entry) as stream:add(entry.filename,stream,entry.file_size)
 elif file['format']=='rar':
  import rarfile
  rarfile.BSDTAR_TOOL=str(Path(os.environ.get('WINDIR','C:/Windows'))/'System32/tar.exe');rarfile.tool_setup(unrar=False,unar=False,bsdtar=True,sevenzip=False,force=True)
  with rarfile.RarFile(path) as archive:
   for entry in archive.infolist():
    if entry.needs_password() or entry.is_symlink() or getattr(entry,'file_redir',None):raise ConversionError('الأرشيف يحتوي حماية أو روابط غير مدعومة.')
    if entry.isdir():add(entry.filename,None,0,True)
    else:
     with archive.open(entry) as stream:add(entry.filename,stream,entry.file_size)
 elif file['format']=='gz':
  with gzip.open(path) as stream:data=stream.read(64*1024*1024+1)
  add(Path(file['name']).stem,BytesIO(data),len(data))
 else:
  with tarfile.open(path,'r:*') as archive:
   for entry in archive:
    if entry.isdir():add(entry.name,None,0,True)
    elif entry.isfile():
     with archive.extractfile(entry) as stream:add(entry.name,stream,entry.size)
    else:raise ConversionError('الروابط والملفات الخاصة داخل الأرشيف غير مسموحة.')
 return result

def repack(file,fmt,target):
 from .engines import ConversionError
 values=members(file)
 if fmt=='zip':
  with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED) as archive:
   for name,data,directory in values:archive.writestr(name.rstrip('/')+'/' if directory else name,data)
 elif fmt in {'tar','tar.gz'}:
  with tarfile.open(target,'w:gz' if fmt=='tar.gz' else 'w') as archive:
   for name,data,directory in values:
    info=tarfile.TarInfo(name);info.type=tarfile.DIRTYPE if directory else tarfile.REGTYPE;info.size=len(data);archive.addfile(info,None if directory else BytesIO(data))
 elif fmt=='gz':
  files=[value for value in values if not value[2]]
  if len(files)!=1:raise ConversionError('GZIP يدعم ملفًا واحدًا. اختر TAR.GZ لجمع عدة ملفات.')
  with gzip.open(target,'wb') as stream:stream.write(files[0][1])
