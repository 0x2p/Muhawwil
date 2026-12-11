"""Read-only, bounded folder ZIP creation inside the existing isolated worker."""
import os,zipfile
from pathlib import Path
from .engines import ConversionError,MAX_EXPANDED,safe_member

MAX_ENTRIES=1000
MAX_FILE=64*1024*1024

def linked(path):return path.is_symlink() or (hasattr(path,'is_junction') and path.is_junction())

def pack_zip(items,destination,notes,progress):
 destination=Path(destination);blocked=destination.parent.parent.resolve();members=[];expected=0
 for item,name in items:
  root=Path(item['path'])
  if linked(root):raise ConversionError('اختر المجلد الأصلي بدل رابط المجلد.')
  if item['format']=='folder' and not root.is_dir():raise ConversionError('المجلد نُقل أو حُذف قبل الضغط.')
  pending=[(root,name)]
  while pending:
   path,archive_name=pending.pop();safe_member(archive_name)
   if linked(path):
    notes.append('تم تجاهل الروابط داخل المجلد؛ الملفات الأصلية باقية.');continue
   if path.resolve().is_relative_to(blocked):continue
   directory=path.is_dir()
   if not directory:
    if not path.is_file():raise ConversionError('أحد ملفات المجلد لم يعد متاحًا.')
    length=path.stat().st_size;expected+=length
    if length>MAX_FILE or expected>MAX_EXPANDED:raise ConversionError('حد ضغط المجلد 256 MB، و64 MB لكل ملف داخله.')
   members.append((path,archive_name,directory))
   if len(members)+len(pending)>MAX_ENTRIES:raise ConversionError('الحد الأقصى 1000 ملف ومجلد داخل ZIP.')
   if directory:
    try:
     with os.scandir(path) as entries:
      for entry in entries:
       pending.append((Path(entry.path),archive_name+'/'+entry.name))
       if len(members)+len(pending)>MAX_ENTRIES:raise ConversionError('الحد الأقصى 1000 ملف ومجلد داخل ZIP.')
    except OSError as exc:raise ConversionError('تعذّر قراءة المجلد كاملًا. تأكد أن ملفاته متاحة.') from exc
 total=0
 with zipfile.ZipFile(destination,'w',zipfile.ZIP_DEFLATED) as archive:
  for index,(path,name,directory) in enumerate(members):
   if linked(path):raise ConversionError('تغيّر أحد الملفات أثناء الضغط؛ حاول مرة ثانية.')
   if directory:archive.writestr(name+'/',b'')
   else:
    count=0
    info=zipfile.ZipInfo.from_file(path,name);info.compress_type=zipfile.ZIP_DEFLATED
    with path.open('rb') as source,archive.open(info,'w') as target:
     while chunk:=source.read(64*1024):
      count+=len(chunk);total+=len(chunk)
      if count>MAX_FILE or total>MAX_EXPANDED:raise ConversionError('تغيّر حجم الملفات وتجاوز حد الضغط المسموح.')
      target.write(chunk)
   progress((index+1)/max(1,len(members))*90)
