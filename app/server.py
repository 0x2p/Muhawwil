from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlsplit, unquote, quote, parse_qs
import concurrent.futures, hashlib, hmac, json, mimetypes, os, re, secrets, shutil, subprocess, sys, tempfile, threading, time
from .registry import ROOT, config, capabilities, conversion_label
from .engines import safe_name
from . import settings, history, operations
from .i18n import language, localize_payload

RUNTIME=ROOT/'.runtime'; FILES=RUNTIME/'files'; JOBS=RUNTIME/'jobs'; PUBLIC=ROOT/'public'
for p in [FILES,JOBS]: p.mkdir(parents=True,exist_ok=True)
TOKEN=secrets.token_urlsafe(32)
MAX_FILE=64*1024*1024
LOCK=threading.RLock(); WORKERS=threading.Semaphore(2); INSPECTORS=threading.Semaphore(2)
jobs={}
ESTIMATORS=threading.Semaphore(2);ESTIMATE_CACHE={};ESTIMATE_LOCK=threading.Lock()
EDITOR_PREVIEWS=threading.Lock()
VIDEO_PREVIEWS=threading.Lock()

def video_grant(fid):return hmac.new(TOKEN.encode(),(fid+'.video').encode(),hashlib.sha256).hexdigest()

def byte_range(header,total):
    if not header:return 0,total-1,False
    match=re.fullmatch(r'bytes=(\d*)-(\d*)',header)
    if not match or not any(match.groups()):raise ValueError('range')
    a,b=match.groups()
    if not a:
        count=int(b)
        if count<=0:raise ValueError('range')
        return max(0,total-count),total-1,True
    start=int(a);end=min(int(b),total-1) if b else total-1
    if start>=total or end<start:raise ValueError('range')
    return start,end,True

def json_read(path): return json.loads(path.read_text(encoding='utf-8'))
def json_write(path,value): path.write_text(json.dumps(value,ensure_ascii=False),encoding='utf-8')
def ident(s): return bool(re.fullmatch(r'[a-f0-9]{32}',s))
def stop_process(proc):
    if proc and proc.poll() is None:
        if os.name=='nt': subprocess.run(['taskkill','/PID',str(proc.pid),'/T','/F'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
        else: proc.kill()

def finish_job(job,state,message=None):
    if not job.get('id'):
        job.update(state=state,progress=100 if state=='completed' else 0)
        if message:job['message']=message
        return
    with operations.exclusive() as db:
        shared=operations.get(job['id'],db) if job.get('id') else None
        if shared and shared['state'] in operations.TERMINAL:state=shared['state']
        elif shared and shared.get('cancelRequested'):state='cancelled'
        job.update(state=state,progress=100 if state=='completed' else 0,completed=time.time())
        if message:job['message']=message
        operations.record(job,db)
    if state=='completed':
        try:history.record(job)
        except Exception:
            job.setdefault('notes',[]).append('تعذّر تسجيل المهمة في سجل الملفات.')
            operations.record(job)

def register_job(job,db):
    job.update(ownerPid=os.getpid(),ownerStarted=operations.identity(os.getpid()))
    operations.record(job,db);jobs[job['id']]=job

def run_job(job):
    with WORKERS:
        try:
            if job['state']=='cancelled' or operations.cancel_requested(job):finish_job(job,'cancelled');return
            with LOCK:
                job['state']='running'
                job['process']=subprocess.Popen([sys.executable,'-m','app.worker','convert',str(job['dir']/'request.json')],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
                operations.record(job)
            proc=job['process'];deadline=time.monotonic()+(900 if job.get('tool') in {'document_convert','spreadsheet','slides','pdf_document','media_audio','media_video','compress','video_edit'} else 180)
            while True:
                if operations.cancel_requested(job):stop_process(proc);finish_job(job,'cancelled');return
                try:proc.wait(timeout=.2);break
                except subprocess.TimeoutExpired:
                    if time.monotonic()>=deadline:
                        stop_process(proc);finish_job(job,'failed','استغرقت المهمة وقتًا أطول من الحد المسموح. قلّل عدد الملفات أو الدقة.');return
            state=json_read(job['dir']/'status.json')
            if operations.cancel_requested(job):finish_job(job,'cancelled');return
            if state.get('state')=='completed':
                # Do not expose 100% before output export/terminal commit finishes.
                job.update({key:value for key,value in state.items() if key not in ('state','progress')});job['progress']=99
                try:job['savedPaths']=settings.export_results(job)
                except Exception:
                    if job.get('source')=='wheel':
                        finish_job(job,'failed','تعذّر حفظ الملف بجانب الأصل. تأكد من صلاحية الكتابة في المجلد وحاول مرة ثانية.');return
                    job.setdefault('notes',[]).append('اكتمل التحويل لكن تعذّر الحفظ في المجلد المحدد. يمكنك تنزيل النتيجة وتغيير المجلد من الإعدادات.')
                finish_job(job,'completed')
            else:finish_job(job,'failed',state.get('message','تعذّر التحويل.'))
        except Exception:
            stop_process(job.get('process'));finish_job(job,'failed','توقّف محرك التحويل قبل اكتمال المهمة.')

def shutdown_jobs():
    for job in list(jobs.values()):
        if job['state'] in operations.ACTIVE:stop_process(job.get('process'));finish_job(job,'cancelled','أُغلقت نافذة العملية قبل اكتمالها.')

def public_job(job):
    value={key:value for key,value in job.items() if key not in ('process','dir','fileIds')}
    return operations.snapshot(value,JOBS)

def activity():
    with LOCK:
        for job in list(jobs.values()):
            if job.get('id') and operations.get(job['id']) is None:operations.record(job)
    return operations.activity(JOBS)

class Handler(BaseHTTPRequestHandler):
    server_version='Muhawwil/1.0'
    def log_message(self,*args): pass
    def headers_ok(self,mutation=False):
        host=self.headers.get('Host','')
        if host not in [f'127.0.0.1:{self.server.server_port}',f'localhost:{self.server.server_port}']:
            self.error(403,'عنوان الاتصال غير مسموح.'); return False
        origin=self.headers.get('Origin')
        if origin and origin not in [f'http://127.0.0.1:{self.server.server_port}',f'http://localhost:{self.server.server_port}']:
            self.error(403,'مصدر الطلب غير مسموح.'); return False
        if mutation and not secrets.compare_digest(self.headers.get('X-Muhawwil-Token',''),TOKEN):
            self.error(403,'أعد تحميل الصفحة لتحديث جلسة العمل.'); return False
        return True
    def common_headers(self):
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('X-Frame-Options','DENY')
        self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' blob:; connect-src 'self'; font-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
        self.send_header('Cache-Control','no-store')
    def send_json(self,value,status=200):
        data=json.dumps(localize_payload(value, language()),ensure_ascii=False).encode(); self.send_response(status); self.common_headers(); self.send_header('Content-Type','application/json; charset=utf-8'); self.send_header('Content-Length',str(len(data))); self.end_headers(); self.wfile.write(data)
    def error(self,status,message): self.send_json(dict(error=message),status)
    def send_english_page(self, path):
        from .i18n import english_page
        data = english_page(path.read_text(encoding='utf-8')).encode('utf-8')
        self.send_response(200)
        self.common_headers()
        self.send_header('Content-Type','text/html; charset=utf-8')
        self.send_header('Content-Length',str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def send_file(self,path,download=False):
        if not path.is_file(): return self.error(404,'الملف غير موجود أو تم مسحه.')
        self.send_response(200); self.common_headers(); self.send_header('Content-Type',mimetypes.guess_type(path.name)[0] or 'application/octet-stream'); self.send_header('Content-Length',str(path.stat().st_size))
        if download: self.send_header('Content-Disposition',"attachment; filename*=UTF-8''"+quote(path.name))
        self.end_headers()
        with path.open('rb') as f: shutil.copyfileobj(f,self.wfile,64*1024)
    def body_json(self):
        length=int(self.headers.get('Content-Length','0'))
        if not 0<length<65536: raise ValueError('حجم الطلب غير صالح.')
        return json.loads(self.rfile.read(length))
    def send_video(self,fid,head=False):
        grant=parse_qs(urlsplit(self.path).query).get('grant',[''])[0]
        if not (secrets.compare_digest(self.headers.get('X-Muhawwil-Token',''),TOKEN) or re.fullmatch('[a-f0-9]{64}',grant) and secrets.compare_digest(grant,video_grant(fid))):return self.error(403,'أعد فتح الفيديو من المحرر.')
        path=FILES/fid/'video-preview.mp4'
        if not path.is_file():return self.error(404,'أضف الفيديو مرة ثانية.')
        total=path.stat().st_size
        try:start,end,partial=byte_range(self.headers.get('Range'),total)
        except (ValueError,OverflowError):
            self.send_response(416);self.common_headers();self.send_header('Content-Range',f'bytes */{total}');self.send_header('Content-Length','0');self.end_headers();return
        self.send_response(206 if partial else 200);self.common_headers();self.send_header('Content-Type','video/mp4');self.send_header('Accept-Ranges','bytes');self.send_header('Content-Length',str(end-start+1))
        if partial:self.send_header('Content-Range',f'bytes {start}-{end}/{total}')
        self.end_headers()
        if head:return
        with path.open('rb') as stream:
            stream.seek(start);remaining=end-start+1
            while remaining:
                data=stream.read(min(65536,remaining))
                if not data:break
                self.wfile.write(data);remaining-=len(data)
    def do_HEAD(self):
        if not self.headers_ok():return
        match=re.fullmatch(r'/api/files/([a-f0-9]{32})/video',urlsplit(self.path).path)
        if match:return self.send_video(match[1],True)
        self.send_response(404);self.send_header('Content-Length','0');self.end_headers()
    def do_GET(self):
        if not self.headers_ok(): return
        path=unquote(urlsplit(self.path).path)
        try:
            if path=='/locales/en.js':
                from .i18n import catalog
                data=('window.muhawwilEnglish = '+json.dumps(catalog(),ensure_ascii=True)+';').encode('ascii')
                self.send_response(200); self.common_headers()
                self.send_header('Content-Type','text/javascript; charset=utf-8')
                self.send_header('Content-Length',str(len(data)))
                self.end_headers(); self.wfile.write(data)
                return
            if path=='/api/config': return self.send_json(config()|dict(token=TOKEN))
            if path=='/api/history':
                if not self.headers_ok(True): return
                return self.send_json(history.entries(check_paths=True))
            if path=='/api/health': return self.send_json(dict(ok=True))
            video=re.fullmatch(r'/api/files/([a-f0-9]{32})/video',path)
            if video:return self.send_video(video[1])
            editor=re.fullmatch(r'/api/files/([a-f0-9]{32})/editor',path)
            if editor:
                if not self.headers_ok(True):return
                folder=FILES/editor[1];meta=json_read(folder/'meta.json')
                from .registry import IMAGE_INPUTS
                if meta['format'] not in IMAGE_INPUTS:return self.error(400,'اختر صورة لفتحها في المحرر.')
                with EDITOR_PREVIEWS:
                    if not (folder/'editor.png').is_file():
                        request=folder/'editor-request.json';json_write(request,meta|dict(path=str(folder/'source')))
                        try:proc=subprocess.run([sys.executable,'-m','app.worker','image-preview',str(request)],cwd=ROOT,timeout=35,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
                        except subprocess.TimeoutExpired:return self.error(408,'استغرق فتح الصورة وقتًا طويلًا. جرّب صورة أصغر.')
                        if proc.returncode:return self.error(400,'تعذّر فتح الصورة. تأكد من صيغتها وسلامتها.')
                return self.send_file(folder/'editor.png')
            if path in ('/api/jobs','/api/activity'):
                if not self.headers_ok(True):return
                value=activity();return self.send_json(value if path=='/api/activity' else value['jobs'])
            m=re.fullmatch(r'/api/jobs/([a-f0-9]{32})/(download|preview|bundle)(?:/([^/]+))?',path)
            if m:
                with LOCK: job=jobs.get(m[1]) or operations.get(m[1])
                if job and 'dir' not in job:job=job|{'dir':JOBS/m[1]}
                if not job or job['state']!='completed': return self.error(404,'النتيجة غير متاحة.')
                if m[2]=='preview': return self.send_file(job['dir']/'preview.png')
                if m[2]=='bundle': return self.send_file(job['dir']/'all-results.zip',True)
                names={r['name'] for r in job.get('results',[])}
                if m[3] not in names: return self.error(404,'النتيجة غير موجودة.')
                return self.send_file(job['dir']/'output'/m[3],True)
            if path.startswith('/api/'): return self.error(404,'المسار غير موجود.')
            relative='index.html' if path=='/' else path.lstrip('/')
            target=(PUBLIC/relative).resolve()
            if not target.is_relative_to(PUBLIC.resolve()): return self.error(403,'المسار غير مسموح.')
            if target == PUBLIC.resolve()/'index.html' and language() == 'en':
                return self.send_english_page(target)
            return self.send_file(target)
        except (BrokenPipeError,ConnectionResetError): pass
        except Exception: self.error(500,'تعذر تنفيذ الطلب.')
    def do_POST(self):
        if not self.headers_ok(True): return
        path=urlsplit(self.path).path
        try:
            if path=='/api/files': return self.upload()
            data=self.body_json()
            if path=='/api/video-preview':return self.video_preview(data)
            if path=='/api/history/delete':
                if not isinstance(data,dict) or ('all' in data and type(data['all']) is not bool) or (data.get('all') and 'ids' in data):return self.error(400,'طلب حذف السجل غير صالح.')
                removed=history.remove(data.get('ids'),all_entries=data.get('all',False))
                return self.send_json(dict(ok=True,deleted=removed))
            if path=='/api/jobs': return self.create_job(data)
            if path=='/api/compression-estimate':return self.compression_estimate(data)
            if path=='/api/activity/reset':
                with LOCK:
                    for job in jobs.values():
                        if operations.get(job['id']) is None:operations.record(job)
                    try:operations.reset()
                    except ValueError as exc:return self.error(409,str(exc))
                return self.send_json(dict(ok=True))
            m=re.fullmatch(r'/api/jobs/([a-f0-9]{32})/cancel',path)
            if m:
                with LOCK:
                    job=jobs.get(m[1])
                    if job and operations.get(m[1]) is None:operations.record(job)
                    shared=operations.request_cancel(m[1])
                    if not shared:return self.error(404,'المهمة غير موجودة.')
                    if job and shared['state']=='cancelled':job.update(state='cancelled',progress=0)
                    if job and shared['state'] in operations.ACTIVE:stop_process(job.get('process'))
                return self.send_json(operations.snapshot(shared,JOBS))
            if path=='/api/clear':
                with LOCK,operations.exclusive() as db:
                    if operations.active_count(db) or any(j['state'] in operations.ACTIVE for j in jobs.values()):return self.error(409,'انتظر انتهاء التحويل أو ألغِ المهام أولًا.')
                    for base in [FILES,JOBS]:
                        for p in base.iterdir():
                            if p.is_dir() and ident(p.name):shutil.rmtree(p,ignore_errors=True)
                    jobs.clear()
                return self.send_json(dict(ok=True))
            if path=='/api/preview-table':
                from .engines import table_rows
                fid=data.get('id','')
                if not ident(fid): return self.error(400,'الملف غير صالح.')
                meta=json_read(FILES/fid/'meta.json')
                if meta['format'] not in ['csv','tsv','json','xlsx']: return self.error(400,'هذا الملف ليس جدولًا.')
                # File sizes and row bounds are enforced by the same parser used for conversion.
                meta['path']=str(FILES/fid/'source')
                rows=table_rows(meta,data.get('options',{})); return self.send_json(dict(rows=rows[:8],count=len(rows)))
            return self.error(404,'المسار غير موجود.')
        except (ValueError,KeyError,FileNotFoundError) as exc: self.error(400,str(exc)[:200] or 'طلب غير صالح.')
        except Exception as exc:
            from .engines import ConversionError
            self.error(400,str(exc) if isinstance(exc,ConversionError) else 'تعذر تنفيذ الطلب. جرّب ملفًا آخر.')
    def upload(self):
        try: length=int(self.headers.get('Content-Length','0'))
        except ValueError: return self.error(400,'حجم الملف غير صالح.')
        if length<=0: return self.error(400,'اختر ملفًا غير فارغ.')
        if length>MAX_FILE: return self.error(413,'حجم الملف أكبر من المسموح. قلّل حجمه وحاول مرة ثانية.')
        with INSPECTORS:
            used=sum(p.stat().st_size for p in RUNTIME.rglob('*') if p.is_file())
            if used+length>1024*1024*1024: return self.error(413,'امسح الملفات المؤقتة قبل إضافة المزيد.')
            fid=secrets.token_hex(16); folder=FILES/fid; folder.mkdir(); src=folder/'source'
            name=safe_name(unquote(self.headers.get('X-Filename','file')))
            remaining=length; self.connection.settimeout(30)
            with src.open('wb') as f:
                while remaining:
                    chunk=self.rfile.read(min(64*1024,remaining))
                    if not chunk: raise ValueError('توقف رفع الملف قبل اكتماله.')
                    f.write(chunk); remaining-=len(chunk)
            json_write(folder/'request.json',dict(path=str(src),name=name))
            try:
                proc=subprocess.run([sys.executable,'-m','app.worker','inspect',str(folder/'request.json')],cwd=ROOT,timeout=25,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
                if proc.returncode: return self.error(400,json_read(folder/'status.json').get('message','الملف غير صالح.'))
                meta=json_read(folder/'meta.json'); meta['id']=fid; json_write(folder/'meta.json',meta); return self.send_json(meta,201)
            except subprocess.TimeoutExpired: return self.error(408,'استغرق فحص الملف وقتًا طويلًا.')
    def compression_estimate(self,data):
        ids=data.get('files',[]);opts=data.get('options',{})
        if not isinstance(ids,list) or not 1<=len(ids)<=30 or not all(isinstance(fid,str) and ident(fid) for fid in ids) or len(set(ids))!=len(ids) or not isinstance(opts,dict):return self.error(400,'طلب تقدير الحجم غير صالح.')
        tool=next(item for item in capabilities() if item['id']=='compress');files=[]
        for fid in ids:
            meta=json_read(FILES/fid/'meta.json');source=FILES/fid/'source'
            if meta['format'] not in tool['inputs'] or not source.is_file():return self.error(400,'أضف ملفات مناسبة للضغط.')
            files.append(meta|{'path':str(source)})
        if sum(file['size'] for file in files)>256*1024*1024 or sum(file.get('pages',0) for file in files)>200:return self.error(400,'قلّل عدد الملفات قبل تقدير الحجم.')
        key=hashlib.sha256(json.dumps([str(FILES),ids,opts],sort_keys=True).encode()).hexdigest()
        with ESTIMATE_LOCK:
            cached=ESTIMATE_CACHE.get(key)
            if cached and time.monotonic()-cached[0]<120:return self.send_json(cached[1])
        if not ESTIMATORS.acquire(blocking=False):return self.error(429,'انتظر لحظة لحساب الحجم المتوقع.')
        try:
            with tempfile.TemporaryDirectory(prefix='estimate-',dir=RUNTIME) as folder:
                manifest=Path(folder)/'request.json';json_write(manifest,dict(files=files,options=opts))
                try:
                    proc=subprocess.run([sys.executable,'-m','app.worker','estimate',str(manifest)],cwd=ROOT,timeout=25,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
                except subprocess.TimeoutExpired:return self.error(408,'التقدير غير متاح الآن؛ تقدر تضغط الملفات مباشرة.')
                if proc.returncode:return self.error(400,'تعذّر تقدير الحجم. تقدر تضغط الملفات مباشرة.')
                value=json_read(Path(folder)/'estimate.json')
            with ESTIMATE_LOCK:
                if len(ESTIMATE_CACHE)>=32:ESTIMATE_CACHE.pop(next(iter(ESTIMATE_CACHE)))
                ESTIMATE_CACHE[key]=(time.monotonic(),value)
            return self.send_json(value)
        finally:ESTIMATORS.release()
    def video_preview(self,data):
        fid=data.get('id') if isinstance(data,dict) else None
        if not isinstance(fid,str) or not ident(fid):return self.error(400,'معرّف الفيديو غير صالح.')
        folder=FILES/fid
        if not (folder/'meta.json').is_file():return self.error(404,'أضف الفيديو مرة ثانية.')
        meta=json_read(folder/'meta.json')
        from .video_editor import VIDEO_INPUTS
        if meta['format'] not in VIDEO_INPUTS or meta.get('hasVideo') is False:return self.error(400,'اختر ملف فيديو مناسبًا للتحرير.')
        with VIDEO_PREVIEWS:
            if not (folder/'video-preview.mp4').is_file() or not (folder/'video-info.json').is_file():
                request=folder/'video-request.json';json_write(request,meta|dict(path=str(folder/'source')))
                proc=None
                try:
                    proc=subprocess.Popen([sys.executable,'-m','app.worker','video-preview',str(request)],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
                    proc.wait(timeout=130)
                except subprocess.TimeoutExpired:
                    stop_process(proc);return self.error(408,'استغرق تجهيز المعاينة وقتًا طويلًا. جرّب فيديو أقصر.')
                if proc.returncode:return self.error(400,'تعذّر تجهيز المعاينة. تأكد من سلامة الفيديو.')
        return self.send_json(json_read(folder/'video-info.json')|dict(url=f'/api/files/{fid}/video?grant={video_grant(fid)}'))
    def create_job(self,data):
        ids=data.get('files',[]); tool=next((t for t in capabilities() if t['id']==data.get('tool')),None); fmt=data.get('format'); opts=data.get('options',{})
        if isinstance(ids,list) and len(ids)>30: return self.error(400,'وصلت للحد المسموح. قلّل عدد الملفات وحاول مرة ثانية.')
        if not isinstance(ids,list) or not ids or len(set(ids))!=len(ids): return self.error(400,'اختر ملفًا واحدًا على الأقل دون تكرار.')
        if tool and tool['id']=='image_edit' and len(ids)!=1:return self.error(400,'احفظ صورة واحدة من المحرر كل مرة.')
        if not tool or fmt not in tool['outputs'] or not isinstance(opts,dict): return self.error(400,'التحويل غير مدعوم.')
        files=[]
        for fid in ids:
            if not isinstance(fid,str) or not ident(fid): return self.error(400,'معرّف ملف غير صالح.')
            meta=json_read(FILES/fid/'meta.json')
            if '*' not in tool['inputs'] and meta['format'] not in tool['inputs']: return self.error(400,'بعض الملفات لا تتوافق مع الأداة المختارة.')
            files.append(meta|dict(path=str(FILES/fid/'source')))
        if sum(f['size'] for f in files)>256*1024*1024: return self.error(413,'حجم الملفات أكبر من المسموح. قلّل عدد الملفات أو أحجامها وحاول مرة ثانية.')
        if sum(f.get('pages',0) for f in files)>200: return self.error(413,'الحد الأقصى للمهمة 200 صفحة.')
        with LOCK,operations.exclusive() as db:
            if operations.active_count(db)>=8: return self.error(429,'قائمة الانتظار ممتلئة؛ انتظر اكتمال بعض المهام.')
            if not all(Path(f['path']).is_file() for f in files):return self.error(400,'أضف الملفات مرة ثانية قبل التحويل.')
            jid=secrets.token_hex(16); folder=JOBS/jid; folder.mkdir()
            json_write(folder/'request.json',dict(files=files,tool=tool['id'],format=fmt,options=opts))
            job=dict(id=jid,tool=tool['id'],dir=folder,source='app',saveDirectory=settings.load()['outputDirectory'],state='queued',progress=0,label=conversion_label(tool,files,fmt),format=fmt,count=len(files),inputNames=[f['name'] for f in files],created=time.time(),fileIds=ids)
            register_job(job,db)
        threading.Thread(target=run_job,args=(job,),daemon=True).start()
        return self.send_json(public_job(job),201)

def serve(port=8765):
    history.import_previous_jobs(JOBS)
    operations.import_previous_jobs(JOBS)
    server=ThreadingHTTPServer(('127.0.0.1',port),Handler); server.daemon_threads=True
    print(f'Muhawwil ready: http://127.0.0.1:{port}',flush=True)
    try: server.serve_forever()
    finally:
        shutdown_jobs()
        server.server_close()
