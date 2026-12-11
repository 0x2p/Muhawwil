"""Native drops enter the existing isolated worker/save/history pipeline."""
from pathlib import Path
import json,secrets,shutil,subprocess,sys,os,time
from . import server,operations
from .shell_files import notify_created
from .registry import capabilities,ROOT,conversion_label

def convert_drop(paths,choice,notify=lambda text:None):
 if not paths:raise ValueError('اختر ملفًا أو مجلدًا أولًا.')
 if len(paths)>30:raise ValueError('وصلت للحد المسموح. قلّل عدد الملفات وحاول مرة ثانية.')
 tool=next((t for t in capabilities() if t['id']==choice['tool']),None)
 if not tool or choice['format'] not in tool['outputs']:raise ValueError('الصيغة غير متاحة.')
 files=[];total=0
 if sum(p.stat().st_size for p in server.RUNTIME.rglob('*') if p.is_file())>1024*1024*1024:raise ValueError('امسح الملفات المؤقتة قبل تحويل المزيد.')
 for value in paths:
  source=Path(value)
  if source.is_dir():
   if tool['id']!='archive_pack' or choice['format']!='zip':raise ValueError('اختر ZIP لضغط المجلد.')
   continue
  if not source.is_file():raise ValueError('الملف أو المجلد غير موجود.')
  size=source.stat().st_size;total+=size
  if size<=0:raise ValueError('اختر ملفًا غير فارغ.')
  if size>server.MAX_FILE:raise ValueError('حجم الملف أكبر من المسموح. قلّل حجمه وحاول مرة ثانية.')
  if total>256*1024*1024:raise ValueError('حجم الملفات أكبر من المسموح. قلّل عدد الملفات أو أحجامها وحاول مرة ثانية.')
 # Reserve the attempt before wheel inspection so other processes can see/cancel it.
 jid=secrets.token_hex(16);folder=server.JOBS/jid
 job={'id':jid,'tool':tool['id'],'dir':folder,'saveDirectory':str(Path(paths[0]).absolute().parent),'source':'wheel','state':'queued','preparing':True,'progress':0,'label':'FILES to '+choice['format'].upper(),'format':choice['format'],'count':len(paths),'inputNames':[Path(p).name for p in paths],'created':time.time(),'fileIds':[],'message':'جارٍ فحص الملفات…'}
 with server.LOCK,operations.exclusive() as db:
  if operations.active_count(db)>=8:raise ValueError('قائمة الانتظار ممتلئة؛ انتظر اكتمال بعض المهام.')
  folder.mkdir();server.register_job(job,db)
 try:
  for value in paths:
   if operations.cancel_requested(job):raise ValueError('تم إلغاء العملية.')
   source=Path(value);fid=secrets.token_hex(16);input_folder=server.FILES/fid;input_folder.mkdir();copy=input_folder/'source'
   if source.is_dir():
    meta={'id':fid,'name':source.name,'format':'folder','size':0,'path':str(source.resolve())}
    server.json_write(input_folder/'meta.json',meta);files.append(meta);continue
   shutil.copyfile(source,copy)
   if copy.stat().st_size>server.MAX_FILE:raise ValueError('تغير حجم الملف أثناء إضافته.')
   server.json_write(input_folder/'request.json',{'path':str(copy),'name':source.name})
   proc=subprocess.run([sys.executable,'-m','app.worker','inspect',str(input_folder/'request.json')],cwd=ROOT,timeout=25,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
   if proc.returncode:raise ValueError(server.json_read(input_folder/'status.json').get('message','ملف غير صالح.'))
   meta=server.json_read(input_folder/'meta.json')
   if '*' not in tool['inputs'] and meta['format'] not in tool['inputs']:raise ValueError('بعض الملفات لا تتوافق مع الصيغة المطلوبة.')
   files.append(meta|{'id':fid,'path':str(copy)})
  if operations.cancel_requested(job):raise ValueError('تم إلغاء العملية.')
  if sum(f.get('pages',0) for f in files)>200:raise ValueError('الحد الأقصى 200 صفحة.')
  if sum(f['size'] for f in files)>256*1024*1024:raise ValueError('حجم الملفات أكبر من المسموح. قلّل عدد الملفات أو أحجامها وحاول مرة ثانية.')
  job.update(label=conversion_label(tool,files,choice['format']),fileIds=[f['id'] for f in files],message='',preparing=False)
  server.json_write(folder/'request.json',{'files':files,'tool':tool['id'],'format':choice['format'],'options':choice.get('options',{})})
  operations.record(job)
 except Exception as exc:
  server.finish_job(job,'failed',str(exc));raise
 notify('جارٍ التحويل إلى '+choice['format'].upper())
 with server.LOCK:server.jobs[jid]=job
 server.run_job(job)
 if job['state']!='completed':raise ValueError('تم إلغاء العملية.' if job['state']=='cancelled' else job.get('message','تعذّر التحويل.'))
 if not job.get('savedPaths'):raise ValueError('اكتمل التحويل لكن تعذّر الحفظ في المجلد المحدد.')
 if len({str(Path(value).absolute().parent) for value in paths})>1:
  job.setdefault('notes',[]).append('حُفظت نتائج المجموعة بجانب أول ملف تم اختياره.');operations.record(job)
 notify_created(job['savedPaths'])
 notify('اكتمل التحويل وحُفظت النتائج بجانب الأصل')
 return job
