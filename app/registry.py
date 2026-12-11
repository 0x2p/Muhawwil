"""Capabilities are the single source of truth for UI and worker validation."""
import importlib.util
import os
from pathlib import Path
import shutil
from PIL import Image, features

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT/'runtime' if (ROOT/'runtime/python/python.exe').is_file() else Path.home()/'.cache/codex-runtimes/codex-primary-runtime/dependencies'
NODE = str(BUNDLE/'node/bin/node.exe') if (BUNDLE/'node/bin/node.exe').is_file() else shutil.which('node') or str(BUNDLE/'node/bin/node.exe')
SHARP = BUNDLE/'node/node_modules/sharp'
HEIF = BUNDLE/'native/libheif/libheif/bin/heif-convert.exe'
FFMPEG = os.environ.get('MUHAWWIL_FFMPEG') or (str(ROOT/'.engines/ffmpeg/bin/ffmpeg.exe') if (ROOT/'.engines/ffmpeg/bin/ffmpeg.exe').is_file() else shutil.which('ffmpeg'))
OFFICE = os.environ.get('MUHAWWIL_OFFICE') or (str(ROOT/'.engines/libreoffice/program/soffice.exe') if (ROOT/'.engines/libreoffice/program/soffice.exe').is_file() else shutil.which('soffice'))
TESSERACT = os.environ.get('MUHAWWIL_TESSERACT') or shutil.which('tesseract')
for p in [Path('C:/Program Files/LibreOffice/program/soffice.exe'),Path('C:/Program Files (x86)/LibreOffice/program/soffice.exe')]:
    if not OFFICE and p.exists(): OFFICE = str(p)
HAS_HEIF=importlib.util.find_spec('pillow_heif') is not None
if HAS_HEIF:
    from pillow_heif import register_heif_opener
    register_heif_opener()
HAS_PDF_DOCX=importlib.util.find_spec('pdf2docx') is not None
HAS_RAR=importlib.util.find_spec('rarfile') is not None and (Path('C:/Windows/System32/tar.exe').is_file() or bool(shutil.which('bsdtar')))
Image.init()
IMAGES = ['png','jpg','webp','bmp','tiff','gif','ico']
if features.check('avif'): IMAGES.append('avif')
if HAS_HEIF: IMAGES.append('heic')
SVG_ENABLED = SHARP.exists() and Path(NODE).is_file()
HAS_YAML = importlib.util.find_spec('yaml') is not None
IMAGE_INPUTS = IMAGES + (['svg'] if SVG_ENABLED else []) + (['heic'] if HEIF.exists() and 'heic' not in IMAGES else [])
GROUPS = [
    dict(id='all', label='كل الأدوات', icon='grid'),
    dict(id='images', label='الصور والأيقونات', icon='image'),
    dict(id='pdf', label='ملفات PDF', icon='file'),
    dict(id='documents', label='المستندات والبيانات', icon='table'),
    dict(id='archive', label='الأرشيف والكتب', icon='archive'),
    dict(id='media', label='الصوت والترجمة', icon='play'),
]
def tool(id,label,group,inputs,outputs,description,multi=False):
    return dict(id=id,label=label,group=group,inputs=inputs,outputs=outputs,description=description,multi=multi)

def capabilities():
    items = [
      tool('image','تحويل الصور','images',IMAGE_INPUTS,[x for x in IMAGES if x!='ico'],'غيّر الصيغة والأبعاد والجودة. الصور المتحركة ومتعددة الصفحات: الإطار الأول.'),
      tool('icon','صناعة أيقونة','images',IMAGE_INPUTS,['ico'],'أيقونة شفافة تجمع مقاسات 16 إلى 256 بكسل.'),
      tool('images_pdf','صور إلى PDF','pdf',IMAGE_INPUTS,['pdf'],'اجمع صورك بالترتيب الذي تختاره في مستند واحد.',True),
      tool('pdf_images','PDF إلى صور','pdf',['pdf'],['png','jpg'],'حوّل كل صفحة إلى صورة، أو اختر صفحات محددة.'),
      tool('pdf_merge','دمج PDF','pdf',['pdf'],['pdf'],'اجمع المستندات بترتيبها في القائمة.',True),
      tool('pdf_pages','ترتيب واستخراج الصفحات','pdf',['pdf'],['pdf'],'اختر الصفحات ورتّبها أو احذفها بتحديد الصفحات التي تريد الاحتفاظ بها.'),
      tool('pdf_split','تقسيم PDF','pdf',['pdf'],['pdf'],'مستند مستقل لكل صفحة مختارة، مع تنزيل جماعي.'),
      tool('pdf_compress','ضغط PDF','pdf',['pdf'],['pdf'],'تحسين دون فقد؛ حجم النتيجة يعتمد على الملف الأصلي.'),
      tool('pdf_text','استخراج نص PDF','pdf',['pdf'],['txt','md','epub'],'للنص الموجود داخل المستند؛ لا يتعرف على النصوص المصوّرة.'),
      tool('pdf_extract','استخراج صور PDF','pdf',['pdf'],['png'],'استخرج الصور المضمّنة في الصفحات.'),
      tool('table','تحويل الجداول','documents',['csv','tsv','xlsx','json'],['csv','tsv','xlsx','json'],'معاينة الورقة والترميز والفاصل. البيانات فقط، دون تنسيق Excel.'),
      tool('data','تحويل البيانات','documents',['json','xml']+(['yaml'] if HAS_YAML else []),['json','xml']+(['yaml'] if HAS_YAML else []),'صيغة XML تستخدم تمثيلًا يحفظ أنواع JSON؛ تُرفض البنى غير المتوافقة.'),
      tool('document_text','استخراج نص مستند','documents',['docx','pptx','odt','html','md','txt','epub'],['txt'],'استخرج محتوى النص؛ التنسيق والصور غير مضمنة.'),
      tool('text_document','النصوص والكتب','archive',['txt','md'],['html','epub'],'نص UTF-8 إلى صفحة HTML آمنة أو كتاب EPUB.'),
      tool('archive_pack','ضغط ملفات','archive',['*'],['zip','tar','tar.gz','gz'],'اجمع الملفات المحددة دون تغيير محتوياتها.',True),
      tool('archive_unpack','فك وإعادة حزم أرشيف','archive',['zip','tar','tar.gz','gz']+(['rar'] if HAS_RAR else []),['zip','tar','tar.gz','gz'],'استخرج بأمان إلى حزمة ZIP قابلة للتنزيل.'),
      tool('subtitles','تحويل الترجمة','media',['srt','vtt'],['srt','vtt','txt'],'تحويل مع ضبط التوقيت؛ تنسيق الأنماط المتقدم غير محفوظ.'),
    ]
    # Prefer real format conversion over legacy text-only extraction routes.
    if OFFICE:
      items.insert(0,tool('document_convert','تحويل المستندات','documents',['docx','pages','md','txt','epub','rtf','rtfd','textclipping','odt','html'],['docx','md','txt','epub','html','pdf'],'المستندات محليًا؛ Pages للإدخال فقط على Windows.'))
      items.insert(0,tool('spreadsheet','تحويل الجداول','documents',['xlsx','xls','ods','csv','tsv'],['xlsx','ods','csv','tsv','pdf'],'تحويل الجداول مع الحفاظ على التنسيق حيث تدعمه الصيغة. XLS للإدخال فقط.'))
      items.insert(0,tool('slides','تحويل العروض','documents',['ppt','pptx','odp'],['pdf','jpg','png'],'كل شريحة إلى صفحة PDF أو صورة. PPT للإدخال فقط.'))
    items.insert(0,tool('pdf_document','تحويل PDF','pdf',['pdf'],(['docx'] if HAS_PDF_DOCX else [])+['pptx','xlsx'],'Word قابل للتحرير؛ الشرائح تحافظ على الشكل كصور؛ Excel يستخرج الجداول والنص.'))
    if FFMPEG:
      items.append(tool('video_edit','تحرير الفيديو','media',['mp4','mov','mkv','webm','avi','wmv'],['mp4'],'قص اللقطات ودمجها، مع سرعة وصوت مستقل لكل لقطة.'))
      items.append(tool('media_video','تحويل الفيديو','media',['mp4','mov','mkv','webm','avi','wmv','gif'],['mp4','mov','mkv','webm','avi','wmv','gif','mp3'],'تحويل الفيديو واستخراج الصوت محليًا.'))
      items.append(tool('media_audio','تحويل الصوت','media',['mp3','m4a','wav','flac','ogg','opus','aiff','wma','aac'],['mp3','m4a','wav','flac','ogg','opus','aiff','wma'],'تحويل الصوت محليًا.'))
    from .compression import IMAGE_INPUTS as COMPRESS_IMAGES,VIDEO_INPUTS,AUDIO_INPUTS
    items.append(tool('image_edit','تحرير الصور','images',IMAGE_INPUTS,['png','jpg','webp'],'حفظ الصورة المعدّلة باسمها الأصلي.'))
    items.append(tool('compress','ضغط الملفات','compression',[fmt for fmt in COMPRESS_IMAGES if fmt in IMAGE_INPUTS]+['pdf']+(VIDEO_INPUTS+AUDIO_INPUTS if FFMPEG else []),['auto'],'ضغط الصور والفيديو والصوت وPDF، مع حجم مستهدف لكل ملف.',True))
    # Archive inputs are repacked, not wrapped in a second archive.
    unpack=next(item for item in items if item['id']=='archive_unpack');items.remove(unpack)
    pack=next(index for index,item in enumerate(items) if item['id']=='archive_pack');items.insert(pack,unpack)
    return items

def config():
    return dict(tools=capabilities(),groups=GROUPS,maxFileMB=64,maxFiles=30,
      optional=[dict(name='المستندات إلى PDF',available=bool(OFFICE),requirement='LibreOffice'),dict(name='الصوت والفيديو',available=bool(FFMPEG),requirement='FFmpeg'),dict(name='التعرّف على النصوص المصوّرة',available=False,requirement='محرك OCR مع العربية'),dict(name='تحويل الصور إلى رسوم SVG',available=False,requirement='محرك تتبّع متجهي')])

def conversion_label(tool,files,fmt):
    """Use the same compact format notation in conversion results and history."""
    if tool['id'] in {'pdf_merge','pdf_pages','pdf_split','pdf_compress','pdf_extract','archive_unpack','compress','image_edit','video_edit'}:
        return tool['label']
    formats={f['format'].upper() for f in files}
    source=next(iter(formats)) if len(formats)==1 else 'FILES'
    return f'{source} to {fmt.upper()}'
