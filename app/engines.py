"""Local conversion engines. Paths are allocated by the server, never by clients."""
from pathlib import Path, PurePosixPath
from io import BytesIO, StringIO
import csv, gzip, html, json, math, re, shutil, subprocess, tarfile, zipfile
from html.parser import HTMLParser
import xml.etree.ElementTree as ET
from PIL import Image, ImageOps, ImageColor
from pypdf import PdfReader, PdfWriter
from . import registry

Image.MAX_IMAGE_PIXELS = 40_000_000
MAX_PAGES = 200
MAX_EXPANDED = 256 * 1024 * 1024
class ConversionError(Exception): pass

def safe_name(name):
    name = re.sub(r'[\x00-\x1f<>:"/\\|?*]', '_', str(name)).strip(' .')[:120]
    return name or 'file'

def read_text(path):
    data = Path(path).read_bytes()
    if len(data)>8*1024*1024: raise ConversionError('الحد الأقصى للملفات النصية 8 ميجابايت.')
    enc = 'utf-16' if data.startswith((b'\xff\xfe',b'\xfe\xff')) else 'utf-8-sig'
    try: return data.decode(enc)
    except UnicodeError: raise ConversionError('احفظ الملف النصي بترميز UTF-8 أو UTF-16 ثم أعد المحاولة.')

def xml_root(text):
    if re.search(r'<!\s*(DOCTYPE|ENTITY)',text,re.I): raise ConversionError('لا تُقبل تعريفات الكيانات الخارجية داخل XML أو SVG.')
    try: return ET.fromstring(text)
    except ET.ParseError: raise ConversionError('بنية XML غير صالحة.')

def check_archive(z):
    infos=z.infolist()
    if len(infos)>1000 or sum(i.file_size for i in infos)>MAX_EXPANDED: raise ConversionError('الأرشيف يتجاوز حدود الفك الآمن.')
    for i in infos:
        safe_member(i.filename)
        if i.flag_bits&1: raise ConversionError('الأرشيف مشفّر؛ فك حمايته قبل التحويل.')
        if ((i.external_attr>>16)&0o170000)==0o120000: raise ConversionError('الروابط الرمزية داخل الأرشيف غير مسموحة.')
        if i.file_size>64*1024*1024 or (i.file_size>1024*1024 and i.file_size/max(1,i.compress_size)>300): raise ConversionError('نسبة ضغط الأرشيف تتجاوز الحد الآمن.')

def safe_member(name):
    path=PurePosixPath(name.replace('\\','/'))
    if path.is_absolute() or '..' in path.parts or ':' in name or '\x00' in name: raise ConversionError('الأرشيف يحتوي مسارًا غير آمن.')
    return str(path)

def inspect_file(path,name):
    path=Path(path); head=path.read_bytes()[:512]
    ext=name.lower().rsplit('.',1)[-1] if '.' in name else ''
    meta=dict(name=safe_name(name),size=path.stat().st_size)
    if not meta['size']: raise ConversionError('الملف فارغ.')
    if head.startswith(b'%PDF-'):
        pdf=PdfReader(path)
        if pdf.is_encrypted: raise ConversionError('ملف PDF محمي بكلمة مرور؛ افتح نسخة غير محمية أولًا.')
        if len(pdf.pages)>MAX_PAGES: raise ConversionError('الحد الأقصى 200 صفحة لكل ملف PDF.')
        return meta|dict(format='pdf',pages=len(pdf.pages))
    if not registry.HAS_HEIF and head[4:8]==b'ftyp' and any(b in head[8:40] for b in [b'heic',b'heix',b'mif1']):
        return meta|dict(format='heic')
    try:
        with Image.open(path) as im:
            if im.width*im.height>Image.MAX_IMAGE_PIXELS: raise ConversionError('الصورة أكبر من 40 مليون بكسل.')
            fmt={'jpeg':'jpg','tif':'tiff','heif':'heic'}.get(im.format.lower(),im.format.lower())
            frames=getattr(im,'n_frames',1)
            ico=sorted(im.ico.sizes()) if fmt=='ico' else None
            im.verify()
            return meta|dict(format=fmt,width=im.width,height=im.height,frames=frames,iconSizes=ico)
    except (Image.DecompressionBombError,Image.DecompressionBombWarning): raise ConversionError('أبعاد الصورة تتجاوز الحد الآمن.')
    except ConversionError: raise
    except Exception: pass
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:
            check_archive(z); names=set(z.namelist()); fmt='zip'
            for marker,value in [('word/document.xml','docx'),('xl/workbook.xml','xlsx'),('ppt/presentation.xml','pptx')]:
                if marker in names: fmt=value
            if ext=='pages' and (any(n.startswith('Index/') and n.endswith('.iwa') for n in names) or 'index.xml' in names or 'index.xml.gz' in names):fmt='pages'
            if ext=='rtfd' and any(n.lower().endswith('.rtf') for n in names):fmt='rtfd'
            if 'mimetype' in names:
                mime=z.read('mimetype')
                if mime==b'application/epub+zip': fmt='epub'
                elif mime==b'application/vnd.oasis.opendocument.text': fmt='odt'
                elif mime==b'application/vnd.oasis.opendocument.spreadsheet': fmt='ods'
                elif mime==b'application/vnd.oasis.opendocument.presentation': fmt='odp'
            meta.update(format=fmt,entries=len(names))
            if fmt=='xlsx':
                from openpyxl import load_workbook
                wb=load_workbook(BytesIO(path.read_bytes()),read_only=True,data_only=False); meta['sheets']=wb.sheetnames; wb.close()
            if fmt=='ods':
                root=xml_root(z.read('content.xml').decode('utf-8'));meta['sheets']=[item.get('{urn:oasis:names:tc:opendocument:xmlns:table:1.0}name') for item in root.iter() if item.tag.endswith('}table')]
            return meta
    if head.startswith(b'\x1f\x8b'): return meta|dict(format='tar.gz' if name.lower().endswith(('.tar.gz','.tgz')) else 'gz')
    if len(head)>=262 and head[257:262]==b'ustar': return meta|dict(format='tar')
    if head.startswith(b'Rar!\x1a\x07'):return meta|dict(format='rar')
    if head.startswith(bytes.fromhex('d0cf11e0a1b11ae1')) and ext in {'xls','ppt'}:
        if ext=='xls':
            import xlrd
            workbook=xlrd.open_workbook(file_contents=path.read_bytes(),on_demand=True)
            try:meta['sheets']=workbook.sheet_names()
            finally:workbook.release_resources()
        return meta|dict(format=ext)
    media={'mp3','wav','aac','m4a','flac','ogg','opus','aiff','aif','wma','mp4','mov','mkv','webm','avi','wmv'}
    if ext in media and registry.FFMPEG:
        from .extended import probe
        data=probe(path);streams=data.get('streams',[])
        if not any(stream.get('codec_type') in {'audio','video'} for stream in streams):raise ConversionError('لا يوجد صوت أو فيديو صالح في الملف.')
        result=meta|dict(format='aiff' if ext=='aif' else ext,duration=float(data.get('format',{}).get('duration') or 0),hasAudio=any(stream.get('codec_type')=='audio' for stream in streams))
        if ext in {'mp4','mov','mkv','webm','avi','wmv'}:
            from .video_editor import describe
            result.update(describe(data))
        return result
    if ext=='textclipping':
        from .extended import clipping_text
        clipping_text(path);return meta|dict(format='textclipping')
    if ext=='rtf' and head.startswith(b'{\\rtf'): return meta|dict(format='rtf')
    try: text=read_text(path)
    except ConversionError:
        return meta|dict(format='binary')
    if '\x00' in text: return meta|dict(format='binary')
    stripped=text.lstrip()
    if '<svg' in stripped[:1000]:
        clean_svg(text); return meta|dict(format='svg')
    if stripped.startswith(('{','[')):
        try: json.loads(text); return meta|dict(format='json')
        except ValueError:
            if ext=='json': raise ConversionError('ملف JSON يحتوي أخطاء في البنية.')
    if ext in ['xml','html','htm'] or stripped.startswith('<?xml'):
        if ext not in ['html','htm']: xml_root(text)
        return meta|dict(format='html' if ext in ['html','htm'] else 'xml')
    return meta|dict(format='md' if ext=='markdown' else ext if ext in ['csv','tsv','txt','md','srt','vtt','yaml'] else 'txt')

def clean_svg(text):
    if len(text)>2*1024*1024: raise ConversionError('الحد الأقصى لـ SVG هو 2 ميجابايت.')
    root=xml_root(text)
    if root.tag.split('}')[-1]!='svg': raise ConversionError('ليس ملف SVG صالحًا.')
    allowed={'svg','g','path','rect','circle','ellipse','line','polyline','polygon','defs','linearGradient','radialGradient','stop','title','desc','clipPath','text','tspan','use'}
    for elem in root.iter():
        if elem.tag.split('}')[-1] not in allowed: raise ConversionError('SVG يحتوي عناصر نشطة أو مضمّنة غير مدعومة.')
        for key,val in elem.attrib.items():
            local=key.split('}')[-1].lower()
            if local.startswith('on') or local=='style' or 'url(' in val.lower() and not re.fullmatch(r'url\(#[\w-]+\)',val):
                raise ConversionError('SVG يحتوي تنسيقًا أو مرجعًا غير آمن.')
            if local=='href' and not re.fullmatch(r'#[\w-]+',val): raise ConversionError('SVG يحتوي مرجعًا خارجيًا.')
    ET.register_namespace('', 'http://www.w3.org/2000/svg')
    return ET.tostring(root,encoding='utf-8')

def number(opts,key,default,low,high):
    try: n=float(opts.get(key,default) if opts.get(key,default) not in ('',None) else default)
    except (TypeError,ValueError): raise ConversionError('قيمة الإعدادات غير صالحة.')
    if not math.isfinite(n) or n<low or n>high: raise ConversionError(f'قيمة {key} خارج النطاق المسموح.')
    return n

def pages(value,count):
    if not value or not str(value).strip(): return list(range(count))
    result=[]
    for token in str(value).replace('،',',').split(','):
        token=token.strip()
        if not re.fullmatch(r'\d+(?:-\d+)?',token): raise ConversionError('اكتب الصفحات مثل: 1-3,5,2')
        p=list(map(int,token.split('-'))); start=p[0]; end=p[-1]
        if not (1<=start<=count and 1<=end<=count): raise ConversionError('رقم صفحة خارج حدود المستند.')
        result.extend(range(start-1,end,1) if end>=start else range(start-1,end-2,-1))
        if len(result)>MAX_PAGES: raise ConversionError('عدد الصفحات المختارة أكبر من الحد المسموح.')
    return result

def image_open(file,opts,work):
    path=Path(file['path']); fmt=file['format']
    if fmt=='svg':
        src=work/'safe.svg'; src.write_bytes(clean_svg(read_text(path))); dest=work/'svg.png'
        subprocess.run([registry.NODE,str(registry.ROOT/'app/render-svg.cjs'),str(src),str(dest)],check=True,timeout=30,capture_output=True)
        path=dest
    elif fmt=='heic' and not registry.HAS_HEIF:
        dest=work/'heic.png'; subprocess.run([str(registry.HEIF),str(path),str(dest)],check=True,timeout=40,capture_output=True); path=dest
    with Image.open(path) as source:
        if source.width*source.height>Image.MAX_IMAGE_PIXELS: raise ConversionError('أبعاد الصورة أكبر من الحد المسموح.')
        selected=source
        if fmt=='ico' and opts.get('iconSize'):
            s=int(number(opts,'iconSize',256,16,256)); available=source.ico.sizes()
            if (s,s) not in available: raise ConversionError('هذا المقاس غير موجود في الأيقونة.')
            selected=source.ico.getimage((s,s))
        im=ImageOps.exif_transpose(selected).convert('RGBA')
    crop=opts.get('crop','none')
    if crop=='square':
        side=min(im.size); im=ImageOps.fit(im,(side,side),method=Image.Resampling.LANCZOS)
    angle=int(number(opts,'rotation',0,0,270))
    if angle not in [0,90,180,270]: raise ConversionError('الدوران يجب أن يكون 0 أو 90 أو 180 أو 270.')
    if angle: im=im.rotate(-angle,expand=True)
    width=int(number(opts,'width',0,0,8192)); height=int(number(opts,'height',0,0,8192))
    if width or height:
        w=width or round(im.width*height/im.height); h=height or round(im.height*width/im.width)
        if w*h>Image.MAX_IMAGE_PIXELS or max(w,h)>8192: raise ConversionError('الأبعاد المطلوبة كبيرة جدًا.')
        if width and height: im.thumbnail((w,h),Image.Resampling.LANCZOS)
        else: im=im.resize((max(1,w),max(1,h)),Image.Resampling.LANCZOS)
    return im

def flatten(im,bg):
    try: color=ImageColor.getrgb(bg)
    except ValueError: raise ConversionError('لون الخلفية غير صالح.')
    out=Image.new('RGB',im.size,color); out.paste(im,mask=im.getchannel('A')); return out

def save_image(im,dest,fmt,opts):
    quality=int(number(opts,'quality',85,10,100)); kw={}
    if fmt in ['jpg','bmp']: im=flatten(im,opts.get('background','#ffffff'))
    if fmt in ['jpg','webp','avif','heic']: kw['quality']=quality
    if fmt=='png': kw['optimize']=True
    if fmt=='tiff': kw['compression']='tiff_deflate'
    if fmt=='ico':
        tile=Image.new('RGBA',(256,256)); im.thumbnail((256,256),Image.Resampling.LANCZOS); tile.alpha_composite(im,((256-im.width)//2,(256-im.height)//2)); im=tile
        kw['sizes']=[(s,s) for s in [16,24,32,48,64,128,256]]
    im.save(dest,format={'jpg':'JPEG','heic':'HEIF'}.get(fmt,fmt.upper()),**kw)

class TextHTML(HTMLParser):
    def __init__(self): super().__init__(); self.parts=[]; self.blocked=0
    def handle_starttag(self,tag,attrs):
        if tag in ['script','style']: self.blocked+=1
        if tag in ['p','div','br','h1','h2','h3','li','tr']: self.parts.append('\n')
    def handle_endtag(self,tag):
        if tag in ['script','style']: self.blocked=max(0,self.blocked-1)
    def handle_data(self,data):
        if not self.blocked: self.parts.append(data)

def extract_document(file):
    path=Path(file['path']); fmt=file['format']
    if fmt in ['txt','md']: return read_text(path)
    if fmt=='html':
        p=TextHTML(); p.feed(read_text(path)); return ''.join(p.parts)
    with zipfile.ZipFile(path) as z:
        check_archive(z)
        if fmt=='docx': names=['word/document.xml']; tags={'t','tab','br'}
        elif fmt=='odt': names=['content.xml']; tags={'p','h'}
        elif fmt=='pptx': names=sorted([n for n in z.namelist() if re.fullmatch(r'ppt/slides/slide\d+\.xml',n)],key=lambda n:int(re.search(r'(\d+)\.xml',n).group(1))); tags={'t'}
        elif fmt=='epub':
            container=xml_root(z.read('META-INF/container.xml').decode('utf-8')); rootfile=next(e for e in container.iter() if e.tag.endswith('rootfile')).attrib['full-path']; safe_member(rootfile)
            opf=xml_root(z.read(rootfile).decode('utf-8')); base=PurePosixPath(rootfile).parent
            entries={e.attrib['id']:e.attrib['href'] for e in opf.iter() if e.tag.endswith('}item')}
            names=[str(base/entries[e.attrib['idref']]) for e in opf.iter() if e.tag.endswith('}itemref')]
            parts=[]
            for name in names:
                safe_member(name); p=TextHTML(); p.feed(z.read(name).decode('utf-8')); parts.append(''.join(p.parts))
            return '\n\n'.join(parts)
        else: raise ConversionError('نوع المستند غير مدعوم.')
        result=[]
        for name in names:
            root=xml_root(z.read(name).decode('utf-8'))
            if fmt=='odt': result.extend(''.join(e.itertext()) for e in root.iter() if e.tag.split('}')[-1] in tags)
            else:
                for e in root.iter():
                    if e.tag.split('}')[-1]=='p':
                        result.append(''.join((n.text or '') if n.tag.split('}')[-1]=='t' else '\t' if n.tag.split('}')[-1]=='tab' else '\n' if n.tag.split('}')[-1]=='br' else '' for n in e.iter()))
        return '\n'.join(result)

def table_rows(file,opts):
    fmt=file['format']; path=Path(file['path'])
    if fmt=='xlsx':
        from openpyxl import load_workbook
        wb=load_workbook(BytesIO(path.read_bytes()),read_only=True,data_only=False)
        try:
            sheet=opts.get('sheet') or wb.sheetnames[0]
            if sheet not in wb.sheetnames: raise ConversionError('ورقة العمل المحددة غير موجودة.')
            ws=wb[sheet]
            if (ws.max_row or 0)>100000 or (ws.max_column or 0)>500: raise ConversionError('الجدول أكبر من حدود المعالجة.')
            rows=[]
            for row in ws.iter_rows(values_only=True):
                if len(rows)>=100000 or len(row)>500: raise ConversionError('الجدول أكبر من حدود المعالجة.')
                rows.append([str(v) if v is not None else '' for v in row])
        finally: wb.close()
    elif fmt=='json':
        data=json.loads(read_text(path))
        if not isinstance(data,list) or not data: raise ConversionError('للتحويل إلى جدول، يجب أن يحتوي JSON قائمة غير فارغة من الصفوف.')
        if all(isinstance(x,dict) for x in data):
            keys=list(dict.fromkeys(k for row in data for k in row))
            rows=[keys]+[[row.get(k,'') for k in keys] for row in data]
        elif all(isinstance(x,list) for x in data): rows=data
        else: raise ConversionError('يجب أن تكون جميع الصفوف كائنات أو قوائم من النوع نفسه.')
        if any(isinstance(v,(list,dict)) for row in rows for v in row): raise ConversionError('البيانات المتداخلة لا تتحول إلى جدول دون تسطيح؛ استخدم أداة تحويل البيانات للحفاظ عليها.')
    else:
        delim='\t' if fmt=='tsv' else opts.get('delimiter',',')
        if delim not in [',',';','\t']: raise ConversionError('الفاصل غير مدعوم.')
        rows=list(csv.reader(StringIO(read_text(path),newline=''),delimiter=delim))
    if len(rows)>100000 or any(len(r)>500 for r in rows): raise ConversionError('الجدول أكبر من حدود المعالجة.')
    return rows

def table_write(rows,path,fmt,opts):
    if fmt in ['csv','tsv']:
        with open(path,'w',encoding='utf-8-sig',newline='') as f: csv.writer(f,delimiter='\t' if fmt=='tsv' else opts.get('delimiter',',')).writerows(rows)
    elif fmt=='xlsx':
        from openpyxl import Workbook
        wb=Workbook(write_only=True); ws=wb.create_sheet('البيانات')
        from openpyxl.cell import WriteOnlyCell
        for row in rows:
            cells=[]
            for value in row:
                cell=WriteOnlyCell(ws,value=value)
                if isinstance(value,str): cell.data_type='s' # never execute imported spreadsheet formulas
                cells.append(cell)
            ws.append(cells)
        wb.save(path)
    else:
        path.write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')

def encode_value(value):
    el=ET.Element('value')
    if isinstance(value,dict):
        el.set('type','object')
        for k,v in value.items(): child=encode_value(v); child.set('key',k); el.append(child)
    elif isinstance(value,list):
        el.set('type','array')
        for v in value: el.append(encode_value(v))
    else:
        el.set('type','null' if value is None else 'boolean' if isinstance(value,bool) else 'number' if isinstance(value,(int,float)) else 'string')
        el.text=json.dumps(value,ensure_ascii=False) if not isinstance(value,str) else value
    return el

def decode_value(el):
    if el.tag!='value': raise ConversionError('XML يجب أن يستخدم بنية value/type التي ينتجها مُحوّل للحفاظ على أنواع البيانات.')
    t=el.get('type')
    if t=='object':
        keys=[c.get('key') for c in el]
        if None in keys or len(keys)!=len(set(keys)): raise ConversionError('مفاتيح XML غير صالحة أو مكررة.')
        return {c.get('key'):decode_value(c) for c in el}
    if t=='array': return [decode_value(c) for c in el]
    if t=='string': return el.text or ''
    if t in ['null','boolean','number']: return json.loads(el.text or 'null')
    raise ConversionError('نوع قيمة XML غير مدعوم.')

def convert(files,tool,fmt,opts,out,progress=lambda x:None):
    out=Path(out); out.mkdir(parents=True,exist_ok=True); scratch=out.parent/'scratch'; scratch.mkdir(exist_ok=True)
    outputs=[]; notes=[]
    def dest(stem,ext):
        p=out/(safe_name(stem)+'.'+ext); i=2
        while p.exists(): p=out/(safe_name(stem)+f'-{i}.'+ext); i+=1
        outputs.append(p); return p
    if tool=='video_edit':
        from .video_editor import edit
        notes.extend(edit(files,opts,scratch,dest,progress))
    elif tool=='compress':
        from .compression import compress
        for i,f in enumerate(files):
            result,extra=compress(f,opts,scratch,lambda value:progress((i+value/100)/len(files)*90))
            ext=f['format'] if result==Path(f['path']) else result.suffix[1:]
            shutil.copyfile(result,dest(Path(f['name']).stem,ext));notes.extend(extra)
            progress((i+1)/len(files)*90)
    elif tool=='images_pdf':
        from reportlab.pdfgen.canvas import Canvas
        from reportlab.lib.utils import ImageReader
        p=dest(Path(files[0]['name']).stem,'pdf'); c=Canvas(str(p))
        for i,f in enumerate(files):
            im=flatten(image_open(f,opts,scratch),opts.get('background','#ffffff'))
            size=opts.get('pageSize','a4'); pw,ph=(595.276,841.89) if size=='a4' else (im.width*.75,im.height*.75)
            if opts.get('orientation')=='landscape' and size=='a4': pw,ph=ph,pw
            c.setPageSize((pw,ph)); margin=24 if size=='a4' else 0; factor=min((pw-margin*2)/im.width,(ph-margin*2)/im.height)
            w,h=im.width*factor,im.height*factor; c.drawImage(ImageReader(im),(pw-w)/2,(ph-h)/2,w,h); c.showPage(); progress((i+1)/len(files)*90)
        c.save()
    elif tool in ['pdf_merge','pdf_pages','pdf_split','pdf_compress']:
        writer=PdfWriter(); total=sum(f.get('pages',1) for f in files); done=0
        for f in files:
            reader=PdfReader(f['path']); selection=pages(opts.get('pages'),len(reader.pages)) if tool!='pdf_merge' else range(len(reader.pages))
            for idx in selection:
                page=reader.pages[idx]; angle=int(number(opts,'rotation',0,0,270))
                if angle not in [0,90,180,270]: raise ConversionError('زاوية الدوران غير صالحة.')
                if angle: page.rotate(angle)
                if tool=='pdf_split':
                    single=PdfWriter(); single.add_page(page); single.remove_annotations(subtypes=['/Link','/Widget']); single.write(dest(Path(f['name']).stem+f'-{idx+1}','pdf'))
                else: writer.add_page(page)
                done+=1; progress(done/max(total,1)*85)
        if tool!='pdf_split':
            writer.remove_annotations(subtypes=['/Link','/Widget'])
            if tool=='pdf_compress':
                writer.compress_identical_objects(remove_duplicates=True,remove_unreferenced=True)
                for page in writer.pages: page.compress_content_streams()
                notes.append('الضغط دون فقد. قد يكون الحجم الناتج قريبًا من الأصل أو أكبر؛ النماذج والتوقيعات التفاعلية لا تُحفظ.')
            else: notes.append('الناتج للقراءة؛ النماذج والتوقيعات التفاعلية لا تُحفظ.')
            writer.write(dest(Path(files[0]['name']).stem,'pdf'))
    elif tool=='archive_pack':
        if any(f['format']=='folder' for f in files) and fmt!='zip':raise ConversionError('المجلدات تدعم ZIP حاليًا.')
        p=dest(files[0]['name'] if files[0]['format']=='folder' else Path(files[0]['name']).stem,fmt); used=set()
        def name(f):
            base=safe_name(f['name']); candidate=base; n=2
            while candidate in used: candidate=f'{n}-{base}'; n+=1
            used.add(candidate); return candidate
        if fmt=='zip':
            if any(f['format']=='folder' for f in files):
                from .folder_archive import pack_zip
                pack_zip([(f,name(f)) for f in files],p,notes,progress)
            else:
                with zipfile.ZipFile(p,'w',zipfile.ZIP_DEFLATED) as z:
                    for i,f in enumerate(files): z.write(f['path'],name(f)); progress((i+1)/len(files)*90)
        elif fmt=='gz':
            if len(files)!=1:raise ConversionError('GZIP يدعم ملفًا واحدًا. اختر TAR.GZ لجمع عدة ملفات.')
            with open(files[0]['path'],'rb') as source,gzip.open(p,'wb') as target:shutil.copyfileobj(source,target)
        else:
            with tarfile.open(p,'w:gz' if fmt=='tar.gz' else 'w') as t:
                for i,f in enumerate(files): t.add(f['path'],arcname=name(f),recursive=False); progress((i+1)/len(files)*90)
    else:
        for i,f in enumerate(files):
            path=Path(f['path']); stem=f['name'][:-7] if f['name'].lower().endswith('.tar.gz') else Path(f['name']).stem
            if tool in ['document_convert','spreadsheet','slides','pdf_document','media_audio','media_video']:
                from . import extended
                target=None
                if tool=='document_convert':extended.document(f,fmt,opts,scratch,dest(stem,fmt),notes)
                elif tool=='spreadsheet':
                    if fmt in {'csv','tsv'}:
                        source=f
                        if f['format'] not in {'xlsx','csv','tsv'}:
                            converted=extended.office(f,'xlsx',scratch);source={'path':str(converted),'format':'xlsx','name':f['name']}
                        table_write(table_rows(source,opts),dest(stem,fmt),fmt,opts)
                    else:shutil.copyfile(extended.office(f,fmt,scratch),dest(stem,fmt))
                elif tool=='slides':
                    pdf=extended.office(f,'pdf',scratch)
                    if fmt=='pdf':shutil.copyfile(pdf,dest(stem,'pdf'))
                    else:
                        pdf_file={'path':str(pdf),'name':stem+'.pdf','format':'pdf','pages':len(PdfReader(pdf).pages)}
                        rendered,extra_notes=convert([pdf_file],'pdf_images',fmt,opts|{'dpi':opts.get('dpi',300)},out,progress);outputs.extend(rendered);notes.extend(extra_notes)
                elif tool=='pdf_document':extended.pdf(f,fmt,opts,scratch,dest(stem,fmt),notes,progress)
                else:extended.media(f,fmt,opts,dest(stem,fmt))
            elif tool in ['image','icon','image_edit']:
                im=image_open(f,opts,scratch); save_image(im,dest(stem,'ico' if tool=='icon' else fmt),'ico' if tool=='icon' else fmt,opts)
                if f.get('frames',1)>1: notes.append('تم تحويل الإطار الأول فقط من الصورة المتحركة أو متعددة الصفحات.')
            elif tool=='pdf_images':
                import pypdfium2 as pdfium
                doc=pdfium.PdfDocument(path); selected=pages(opts.get('pages'),len(doc)); dpi=number(opts,'dpi',300,72,300)
                try:
                    for n,idx in enumerate(selected):
                        page=doc[idx]; w,h=page.get_size()
                        if w*h*(dpi/72)**2>40_000_000: raise ConversionError('الصفحة كبيرة جدًا لهذه الدقة؛ اختر دقة أقل.')
                        bitmap=page.render(scale=dpi/72,rotation=int(number(opts,'rotation',0,0,270)),may_draw_forms=False)
                        im=bitmap.to_pil().convert('RGBA'); save_image(im,dest(stem if len(selected)==1 else stem+f'-صفحة-{idx+1}',fmt),fmt,opts); bitmap.close(); page.close()
                        progress((i+(n+1)/len(selected))/len(files)*90)
                finally: doc.close()
            elif tool in ['pdf_text','pdf_extract']:
                reader=PdfReader(path); selected=pages(opts.get('pages'),len(reader.pages))
                if tool=='pdf_text':
                    text='\n\n'.join(reader.pages[n].extract_text() or '' for n in selected)
                    if not text.strip(): raise ConversionError('لم يُعثر على نص قابل للاستخراج. قد يحتاج الملف إلى OCR.')
                    if fmt=='epub':
                        from .extended import epub
                        epub(text,stem,dest(stem,'epub'));notes.append('EPUB يحفظ النص المستخرج؛ الصور وتخطيط PDF لا تنتقل.')
                    else:dest(stem,fmt).write_text(text,encoding='utf-8')
                else:
                    for n in selected:
                        for j,img in enumerate(reader.pages[n].images):
                            im=Image.open(BytesIO(img.data)).convert('RGBA'); im.save(dest(stem+f'-{n+1}-{j+1}','png'))
                    if not outputs: raise ConversionError('لا توجد صور مضمّنة قابلة للاستخراج.')
            elif tool=='table': table_write(table_rows(f,opts),dest(stem,fmt),fmt,opts); notes.append('البيانات فقط؛ صيغ Excel تحفظ كنصوص، وتنسيق الخلايا غير محفوظ. JSON الناتج قائمة صفوف تحفظ الأعمدة المكررة.')
            elif tool=='data':
                if f['format']=='xml': data=decode_value(xml_root(read_text(path)))
                elif f['format']=='yaml':
                    import yaml
                    data=yaml.safe_load(read_text(path))
                else: data=json.loads(read_text(path))
                p=dest(stem,fmt)
                if fmt=='xml': p.write_bytes(ET.tostring(encode_value(data),encoding='utf-8',xml_declaration=True))
                elif fmt=='yaml':
                    import yaml
                    p.write_text(yaml.safe_dump(data,allow_unicode=True),encoding='utf-8')
                else: p.write_text(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
            elif tool=='document_text': dest(stem,'txt').write_text(extract_document(f),encoding='utf-8')
            elif tool=='text_document':
                text=read_text(path); body='<html xmlns="http://www.w3.org/1999/xhtml" lang="ar" dir="rtl"><head><meta charset="utf-8"/><title>'+html.escape(stem)+'</title></head><body>'+''.join('<p>'+html.escape(p)+'</p>' for p in text.splitlines())+'</body></html>'
                if fmt=='html': dest(stem,'html').write_text('<!DOCTYPE html>'+body,encoding='utf-8')
                else:
                    with zipfile.ZipFile(dest(stem,'epub'),'w') as z:
                        z.writestr('mimetype','application/epub+zip',compress_type=zipfile.ZIP_STORED)
                        z.writestr('META-INF/container.xml','<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="content.opf" media-type="application/oebps-package+xml"/></rootfiles></container>')
                        z.writestr('chapter.xhtml',body)
                        z.writestr('nav.xhtml','<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops"><head><title>Contents</title></head><body><nav epub:type="toc"><ol><li><a href="chapter.xhtml">'+html.escape(stem)+'</a></li></ol></nav></body></html>')
                        z.writestr('content.opf','<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="id"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:identifier id="id">urn:muhawwil:book</dc:identifier><dc:title>'+html.escape(stem)+'</dc:title><dc:language>ar</dc:language><meta property="dcterms:modified">2026-10-22T00:00:00Z</meta></metadata><manifest><item id="chapter" href="chapter.xhtml" media-type="application/xhtml+xml"/><item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/></manifest><spine page-progression-direction="rtl"><itemref idref="chapter"/></spine></package>')
            elif tool=='archive_unpack':
                from .extended import repack
                repack(f,fmt,dest(stem,fmt))
            elif tool=='subtitles':
                text=read_text(path).replace('\r\n','\n'); shift=number(opts,'timeShift',0,-86400,86400)
                pattern=r'(?:(\d{2,}):)?(\d{2}):(\d{2})[,.](\d{3})'
                def timing(m):
                    if int(m[2])>=60 or int(m[3])>=60: raise ConversionError('توقيت الترجمة غير صالح.')
                    ms=max(0,round(((int(m[1] or 0)*3600+int(m[2])*60+int(m[3]))+shift)*1000)+int(m[4])); hours,ms=divmod(ms,3600000); minutes,ms=divmod(ms,60000); seconds,ms=divmod(ms,1000)
                    return f'{hours:02}:{minutes:02}:{seconds:02}{"," if fmt=="srt" else "."}{ms:03}'
                cues=[]
                for block in re.split(r'\n\s*\n',text.strip()):
                    lines=block.splitlines(); pos=next((j for j,line in enumerate(lines) if '-->' in line),None)
                    if pos is None: continue
                    times=list(re.finditer(pattern,lines[pos]))
                    if len(times)!=2: raise ConversionError('توقيت الترجمة غير صالح.')
                    stamps=timing(times[0])+' --> '+timing(times[1])
                    cues.append(stamps+'\n'+'\n'.join(lines[pos+1:]))
                if not cues: raise ConversionError('لم يتم العثور على مقاطع ترجمة صالحة.')
                if fmt=='txt':
                    dest(stem,'txt').write_text('\n\n'.join(cue.split('\n',1)[1] for cue in cues),encoding='utf-8');continue
                result=('WEBVTT\n\n' if fmt=='vtt' else '')+'\n\n'.join((str(j+1)+'\n' if fmt=='srt' else '')+c for j,c in enumerate(cues))+'\n'
                dest(stem,fmt).write_text(result,encoding='utf-8')
            elif tool=='office':
                profile=(scratch/'office-profile').resolve().as_uri()
                subprocess.run([registry.OFFICE,'-env:UserInstallation='+profile,'--headless','--convert-to','pdf','--outdir',str(out),str(path)],check=True,capture_output=True,timeout=120)
                p=out/(path.stem+'.pdf')
                if not p.exists(): raise ConversionError('لم يتمكن محرك Office من تحويل الملف.')
                target=dest(stem,'pdf'); p.replace(target)
            elif tool=='media':
                args=[registry.FFMPEG,'-nostdin','-v','error','-protocol_whitelist','file,pipe','-i',str(path)]
                start=number(opts,'start',0,0,86400); duration=number(opts,'duration',60,1,3600)
                if start: args+=['-ss',str(start)]
                if opts.get('duration'): args+=['-t',str(duration)]
                if fmt in ['mp3','wav','flac','ogg']: args+=['-vn']
                if fmt=='gif': args+=['-t',str(min(duration,30)),'-vf','fps=12,scale=640:-2']
                elif fmt in ['mp4','webm']: args+=['-vf','scale=min(1280\\,iw):-2']
                subprocess.run(args+['-y',str(dest(stem,fmt))],check=True,capture_output=True,timeout=150)
            else: raise ConversionError('أداة التحويل غير متاحة.')
            progress((i+1)/len(files)*90)
    if not outputs: raise ConversionError('لم يتم إنشاء ملفات ناتجة.')
    return outputs,list(dict.fromkeys(notes))
