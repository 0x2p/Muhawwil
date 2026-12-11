"""Persistent conversion metadata, independent of temporary files."""
import sqlite3, json, time, re
from contextlib import contextmanager
from pathlib import Path
DATABASE=Path(__file__).resolve().parents[1]/'history.sqlite3'
@contextmanager
def connect():
 db=sqlite3.connect(DATABASE,timeout=10)
 db.execute('CREATE TABLE IF NOT EXISTS conversions (id TEXT PRIMARY KEY, completed REAL, payload TEXT)')
 db.execute('CREATE TABLE IF NOT EXISTS history_removed (id TEXT PRIMARY KEY)')
 try:
  with db:yield db
 finally:db.close()
def record(job):
 if job.get('state')!='completed' or not job.get('id'):return
 item={k:job.get(k) for k in ['id','label','format','count','created','inputNames','results','savedPaths','saveDirectory']}
 with connect() as db:
  db.execute('BEGIN IMMEDIATE')
  if db.execute('SELECT 1 FROM history_removed WHERE id=?',(item['id'],)).fetchone():return
  previous=db.execute('SELECT completed FROM conversions WHERE id=?',(item['id'],)).fetchone()
  item['completed']=previous[0] if previous else job.get('completed') or time.time()
  db.execute('INSERT OR REPLACE INTO conversions VALUES (?,?,?)',(item['id'],item['completed'],json.dumps(item,ensure_ascii=False)))
def entries(check_paths=False):
 with connect() as db:rows=db.execute('SELECT payload FROM conversions ORDER BY completed DESC').fetchall()
 items=[json.loads(row[0]) for row in rows]
 if not check_paths:return items
 visible=[]
 for item in items:
  paths=item.get('savedPaths') or [];indices=[]
  for index,path in enumerate(paths):
   try:exists=isinstance(path,str) and bool(path) and Path(path).is_file()
   except (OSError,ValueError):exists=False
   if exists:indices.append(index)
  results=item.get('results') or [];display=[]
  for index in range(max(len(results),len(paths))):
   path=paths[index] if index<len(paths) else None
   name=results[index].get('name') if index<len(results) else None
   if not name:name=Path(path).name if isinstance(path,str) and path else 'نتيجة التحويل'
   display.append({'name':name,'path':path if index in indices else None,'index':index})
  visible.append(item|{'savedPaths':[paths[index] for index in indices],'savedPathIndices':indices,'displayResults':display})
 return visible

def remove(identifiers=None,all_entries=False):
 if not all_entries and (not isinstance(identifiers,list) or not identifiers or any(not isinstance(value,str) or not re.fullmatch('[a-f0-9]{32}',value) for value in identifiers)):raise ValueError('حدّد السجلات المطلوب حذفها.')
 with connect() as db:
  db.execute('BEGIN IMMEDIATE')
  if all_entries:ids=[row[0] for row in db.execute('SELECT id FROM conversions')]
  else:ids=[value for value in set(identifiers) if db.execute('SELECT 1 FROM conversions WHERE id=?',(value,)).fetchone()]
  db.executemany('INSERT OR IGNORE INTO history_removed VALUES (?)',[(value,) for value in ids])
  db.executemany('DELETE FROM conversions WHERE id=?',[(value,) for value in ids])
 return len(ids)

def result_path(identifier,index,from_operations=False):
 table='operations' if from_operations else 'conversions'
 with connect() as db:row=db.execute('SELECT payload FROM '+table+' WHERE id=?',(identifier,)).fetchone()
 if not row:raise ValueError('السجل غير موجود.')
 paths=json.loads(row[0]).get('savedPaths') or []
 if not isinstance(index,int) or index<0 or index>=len(paths):raise ValueError('النتيجة غير موجودة.')
 path=Path(paths[index])
 if not path.is_file():raise ValueError('الملف نُقل أو حُذف من مكان الحفظ.')
 return path

def import_previous_jobs(directory):
 """Retain metadata for completed jobs created before persistent history."""
 with connect() as db:
  known={row[0] for row in db.execute('SELECT id FROM conversions UNION SELECT id FROM history_removed')}
  try:ledger={row[0]:json.loads(row[1]) for row in db.execute('SELECT id,payload FROM operations')}
  except sqlite3.OperationalError:ledger={}
 import re
 for folder in Path(directory).iterdir():
  if folder.name in known or not folder.is_dir() or not re.fullmatch('[a-f0-9]{32}',folder.name):continue
  if folder.name in ledger:
   if ledger[folder.name]['state']=='completed':record(ledger[folder.name])
   continue
  try:
   state=json.loads((folder/'status.json').read_text(encoding='utf-8'));request=json.loads((folder/'request.json').read_text(encoding='utf-8'))
   if state.get('state')!='completed':continue
   record(state|{'id':folder.name,'label':request['tool'],'format':request['format'],'count':len(request['files']),'inputNames':[f['name'] for f in request['files']],'created':folder.stat().st_mtime,'savedPaths':[]})
  except (OSError,ValueError,KeyError):continue
