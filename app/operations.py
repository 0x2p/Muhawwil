"""Shared operation ledger: one stable ID per attempt, across UI/wheel processes."""
from contextlib import contextmanager
import ctypes,json,math,os,re,time
from pathlib import Path
from . import history

ACTIVE={'queued','running'}
TERMINAL={'completed','failed','cancelled'}
FIELDS=('id','state','label','format','count','created','completed','progress','inputNames','results','savedPaths','saveDirectory','notes','message','preview','source','ownerPid','ownerStarted','cancelRequested','preparing')

def identity(pid):
 if os.name!='nt':
  try:os.kill(pid,0);return str(pid)
  except OSError:return None
 from ctypes import wintypes as W
 kernel=ctypes.WinDLL('kernel32',use_last_error=True);kernel.OpenProcess.argtypes=[W.DWORD,W.BOOL,W.DWORD];kernel.OpenProcess.restype=W.HANDLE
 kernel.GetProcessTimes.argtypes=[W.HANDLE,*([ctypes.POINTER(W.FILETIME)]*4)];kernel.CloseHandle.argtypes=[W.HANDLE]
 kernel.GetExitCodeProcess.argtypes=[W.HANDLE,ctypes.POINTER(W.DWORD)]
 handle=kernel.OpenProcess(0x1000,False,pid)
 if not handle:return None
 try:
  code=W.DWORD();times=[W.FILETIME() for _ in range(4)]
  if not kernel.GetExitCodeProcess(handle,ctypes.byref(code)) or code.value!=259:return None
  if not kernel.GetProcessTimes(handle,*[ctypes.byref(value) for value in times]):return None
  return str((times[0].dwHighDateTime<<32)|times[0].dwLowDateTime)
 finally:kernel.CloseHandle(handle)

def schema(db):
 db.execute('CREATE TABLE IF NOT EXISTS operations (id TEXT PRIMARY KEY, state TEXT NOT NULL, created REAL NOT NULL, payload TEXT NOT NULL)')
 db.execute('CREATE TABLE IF NOT EXISTS operation_resets (id TEXT PRIMARY KEY)')

def migrate(db):
 db.execute("""INSERT OR IGNORE INTO operations (id,state,created,payload)
 SELECT id,'completed',COALESCE(json_extract(payload,'$.created'),completed),
 json_set(payload,'$.state','completed','$.progress',100,'$.completed',completed)
 FROM conversions""")

@contextmanager
def exclusive():
 with history.connect() as db:
  schema(db);db.commit();db.execute('BEGIN IMMEDIATE');yield db

def record(job,db=None):
 if not job.get('id') or not re.fullmatch('[a-f0-9]{32}',job['id']):return
 if job.get('state') not in ACTIVE|TERMINAL:return
 item={key:job[key] for key in FIELDS if key in job};item.setdefault('created',time.time())
 if item['state']=='completed':item['progress']=100
 elif item['state'] in TERMINAL:item['progress']=0
 if db is None:
  with exclusive() as connection:return record(item,connection)
 old=db.execute('SELECT payload FROM operations WHERE id=?',(item['id'],)).fetchone()
 if old:
  previous=json.loads(old[0])
  # A late worker response cannot resurrect a cancelled/failed/completed attempt.
  if previous['state'] in TERMINAL and item['state']!=previous['state']:return
  if previous.get('cancelRequested') and item['state'] in ACTIVE:item['cancelRequested']=True
 db.execute('INSERT INTO operations VALUES (?,?,?,?) ON CONFLICT(id) DO UPDATE SET state=excluded.state,payload=excluded.payload',
            (item['id'],item['state'],item['created'],json.dumps(item,ensure_ascii=False)))

def get(identifier,db=None):
 if db is None:
  with history.connect() as connection:schema(connection);return get(identifier,connection)
 row=db.execute('SELECT payload FROM operations WHERE id=?',(identifier,)).fetchone()
 return json.loads(row[0]) if row else None

def cancel_requested(job):
 value=get(job['id']) if job.get('id') else None
 return bool(value and (value.get('cancelRequested') or value['state']=='cancelled'))

def request_cancel(identifier):
 with exclusive() as db:
  job=get(identifier,db)
  if job is None:return None
  if job['state'] in ACTIVE:
   job['cancelRequested']=True
   if job['state']=='queued' and not job.get('preparing'):job.update(state='cancelled',progress=0,completed=time.time())
   record(job,db)
  return job

def reconcile(db):
 owners={}
 for payload, in db.execute("SELECT payload FROM operations WHERE state IN ('queued','running')").fetchall():
  job=json.loads(payload);pid=job.get('ownerPid')
  if not pid:continue
  if pid not in owners:owners[pid]=identity(pid)
  if owners[pid] is not None and owners[pid]==job.get('ownerStarted'):continue
  finished=db.execute('SELECT payload FROM conversions WHERE id=?',(job['id'],)).fetchone()
  if finished:job.update(json.loads(finished[0]),state='completed',progress=100)
  else:job.update(state='cancelled' if job.get('cancelRequested') else 'failed',progress=0,completed=time.time(),message='توقّفت العملية قبل اكتمالها. حاول مرة ثانية.')
  record(job,db)

def active_count(db):
 schema(db);reconcile(db)
 return db.execute("SELECT COUNT(*) FROM operations WHERE state IN ('queued','running')").fetchone()[0]

def reset():
 """Hide existing attempts atomically; retain history, files and stable IDs."""
 with exclusive() as db:
  migrate(db)
  if active_count(db):raise ValueError('انتظر انتهاء التحويل أو ألغِ المهام أولًا.')
  db.execute('INSERT OR IGNORE INTO operation_resets SELECT id FROM operations')

def import_previous_jobs(directory):
 """Recover old attempts once at startup; stable IDs prevent duplicate counts."""
 from .registry import capabilities,conversion_label
 tools={tool['id']:tool for tool in capabilities()}
 with history.connect() as db:
  schema(db);migrate(db);known={row[0] for row in db.execute('SELECT id FROM operations')}
 for folder in Path(directory).iterdir():
  if folder.name in known or not folder.is_dir() or not re.fullmatch('[a-f0-9]{32}',folder.name):continue
  try:
   request=json.loads((folder/'request.json').read_text(encoding='utf-8'));status=json.loads((folder/'status.json').read_text(encoding='utf-8'))
   files=request['files'];tool=tools.get(request['tool']);state=status.get('state')
   if state=='completed':continue  # Imported by persistent file history first.
   job=dict(id=folder.name,state='cancelled' if state=='cancelled' else 'failed',format=request['format'],count=len(files),inputNames=[file['name'] for file in files],created=(folder/'request.json').stat().st_mtime,completed=(folder/'status.json').stat().st_mtime,progress=0,message=status.get('message') or 'توقّفت العملية قبل اكتمالها.')
   job['label']=conversion_label(tool,files,request['format']) if tool else request['tool'];record(job)
  except (OSError,ValueError,KeyError,TypeError):continue

def snapshot(job,directory):
 value=dict(job);state=value['state'];folder=Path(directory)/value['id']
 if state in ACTIVE:
  try:
   fresh=json.loads((folder/'status.json').read_text(encoding='utf-8'))
   if fresh.get('state')=='running':value['progress']=fresh.get('progress',0)
   elif fresh.get('state')=='completed':value.update(progress=99,message='جارٍ حفظ النتائج…')
  except (OSError,ValueError):pass
 try:progress=float(value.get('progress',0));progress=progress if math.isfinite(progress) else 0
 except (TypeError,ValueError):progress=0
 value['progress']=100 if state=='completed' else round(max(0,min(99,progress))) if state in ACTIVE else 0
 value['results']=value.get('results') or [];value['count']=max(0,int(value.get('count') or 0))
 value['resultCount']=len(value['results']) if state=='completed' else 0
 value['cacheAvailable']=state=='completed' and bool(value['results']) and all((folder/'output'/result['name']).is_file() for result in value['results'])
 value['preview']=value.get('preview',False) and (folder/'preview.png').is_file()
 value['bundleAvailable']=value['cacheAvailable'] and (folder/'all-results.zip').is_file()
 for key in ('ownerPid','ownerStarted'):value.pop(key,None)
 return value

def activity(directory,limit=100):
 with history.connect() as db:
  schema(db);migrate(db);reconcile(db)
  summary=dict(total=0,completed=0,active=0,failed=0,cancelled=0,inputs=0,results=0)
  visible='id NOT IN (SELECT id FROM operation_resets)'
  for state,count in db.execute('SELECT state,COUNT(*) FROM operations WHERE '+visible+' GROUP BY state'):
   summary['total']+=count;summary['active' if state in ACTIVE else state]+=count
  for count,results in db.execute("SELECT json_extract(payload,'$.count'),json_array_length(json_extract(payload,'$.results')) FROM operations WHERE state='completed' AND "+visible):
   summary['inputs']+=max(0,int(count or 0));summary['results']+=max(0,int(results or 0))
  rows=db.execute('SELECT payload FROM operations WHERE '+visible+' ORDER BY created DESC,id DESC LIMIT ?',(limit,)).fetchall()
 return {'summary':summary,'jobs':[snapshot(json.loads(row[0]),directory) for row in reversed(rows)]}
