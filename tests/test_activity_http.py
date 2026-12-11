import json,os,subprocess,sys,tempfile,threading,time,unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from PIL import Image
from app import history,operations,server,settings
from app.engines import inspect_file

class ActivityHTTPTests(unittest.TestCase):
 def setUp(self):
  self.stack=ExitStack();self.addCleanup(self.stack.close)
  self.root=Path(self.stack.enter_context(tempfile.TemporaryDirectory(dir=server.ROOT/'test-results')))
  for key,value in [('RUNTIME',self.root),('FILES',self.root/'files'),('JOBS',self.root/'jobs'),('jobs',{})]:self.stack.enter_context(patch.object(server,key,value))
  server.FILES.mkdir();server.JOBS.mkdir();self.stack.enter_context(patch.object(history,'DATABASE',self.root/'history.sqlite3'));self.stack.enter_context(patch.object(settings,'CONFIG',self.root/'preferences.json'));settings.save(str(self.root/'saved'))
  self.http=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler);self.http.daemon_threads=True
  threading.Thread(target=self.http.serve_forever,daemon=True).start();self.addCleanup(self.close)
 def close(self):server.shutdown_jobs();self.http.shutdown();self.http.server_close()
 def request(self,path,body=None,raw=False):
  request=Request(f'http://127.0.0.1:{self.http.server_port}'+path,data=None if body is None else json.dumps(body).encode(),headers={'X-Muhawwil-Token':server.TOKEN,'Content-Type':'application/json'})
  with urlopen(request,timeout=10) as response:data=response.read();return data if raw else json.loads(data)
 def image(self,number):
  source=self.root/f'original-{number}.png';Image.new('RGB',(30,20),'purple').save(source)
  fid=f'{number:032x}';folder=server.FILES/fid;folder.mkdir();(folder/'source').write_bytes(source.read_bytes());server.json_write(folder/'meta.json',inspect_file(source,source.name)|{'id':fid})
  return fid,source
 def test_history_refresh_checks_paths_and_filters_partial_batches_without_erasing_history(self):
  first,source=self.image(1);second,_=self.image(2)
  job=self.request('/api/jobs',{'files':[first,second],'tool':'image','format':'jpg','options':{}});self.wait(job['id'],'completed')
  paths=[Path(path) for path in history.entries()[0]['savedPaths']];original=paths[0].read_bytes()
  self.assertEqual(len(self.request('/api/history')[0]['savedPaths']),2)
  paths[0].unlink();remaining=self.request('/api/history')[0]
  self.assertEqual(remaining['savedPaths'],[str(paths[1])]);self.assertEqual(remaining['savedPathIndices'],[1])
  moved=paths[1].with_name('moved.jpg');paths[1].rename(moved)
  self.assertEqual(self.request('/api/history')[0]['savedPaths'],[]);self.assertEqual(len(history.entries()),1)
  paths[0].write_bytes(original);self.assertEqual(self.request('/api/history')[0]['savedPathIndices'],[0])
  self.assertTrue(source.is_file());self.assertTrue(moved.is_file())
 def test_compression_job_exports_original_names_records_real_sizes_and_counts_once(self):
  first,source=self.image(1);second,other=self.image(2);before=[source.read_bytes(),other.read_bytes()]
  job=self.request('/api/jobs',{'files':[first,second],'tool':'compress','format':'auto','options':{'targetBytes':1024}})
  data,completed=self.wait(job['id'],'completed')
  self.assertEqual(completed['label'],'ضغط الملفات');self.assertEqual(completed['count'],2);self.assertEqual(completed['resultCount'],2);self.assertEqual(completed['progress'],100)
  self.assertEqual(data['summary']['completed'],1)
  self.assertEqual([result['name'] for result in completed['results']],['original-1.png','original-2.png'])
  for index,result in enumerate(completed['results']):
   saved=history.result_path(job['id'],index);self.assertEqual(result['size'],saved.stat().st_size);self.assertEqual(saved.read_bytes(),before[index])
  self.assertEqual(source.read_bytes(),before[0]);self.assertEqual(other.read_bytes(),before[1])
 def test_compression_estimate_is_authenticated_read_only_and_cached(self):
  fid,source=self.image(1);before=source.read_bytes();request={'files':[fid],'options':{'strength':50}}
  unauth=Request(f'http://127.0.0.1:{self.http.server_port}/api/compression-estimate',data=json.dumps(request).encode(),headers={'Content-Type':'application/json'})
  with self.assertRaises(HTTPError) as forbidden:urlopen(unauth,timeout=5)
  self.assertEqual(forbidden.exception.code,403)
  value=self.request('/api/compression-estimate',request);self.assertTrue(value['available']);self.assertEqual(value['before'],len(before));self.assertEqual(value,self.request('/api/compression-estimate',request))
  self.assertEqual(self.request('/api/activity')['summary']['total'],0);self.assertEqual(self.request('/api/history'),[]);self.assertEqual(source.read_bytes(),before);self.assertEqual(list((self.root/'saved').iterdir()),[])
  self.assertFalse(list(self.root.glob('estimate-*')))
 def test_compression_estimate_rejects_paths_duplicates_and_invalid_options(self):
  fid,_=self.image(1)
  for request in [{'files':['../source']},{'files':[fid,fid]},{'files':[fid],'options':{'strength':999}}]:
   with self.subTest(request=request),self.assertRaises(HTTPError) as invalid:self.request('/api/compression-estimate',request)
   self.assertEqual(invalid.exception.code,400)
 def test_image_editor_source_is_authenticated_normalized_and_read_only(self):
  from io import BytesIO
  fid,source=self.image(1);before=source.read_bytes();url=f'http://127.0.0.1:{self.http.server_port}/api/files/{fid}/editor'
  with self.assertRaises(HTTPError) as forbidden:urlopen(url,timeout=5)
  self.assertEqual(forbidden.exception.code,403)
  data=self.request(f'/api/files/{fid}/editor',raw=True)
  with Image.open(BytesIO(data)) as normalized:self.assertEqual(normalized.size,(30,20));self.assertEqual(normalized.convert('RGB').getpixel((15,10)),(128,0,128))
  self.assertEqual(self.request(f'/api/files/{fid}/editor',raw=True),data);self.assertEqual(source.read_bytes(),before);self.assertEqual(self.request('/api/activity')['summary']['total'],0)
  # EXIF rotation must be baked into the editable pixels, never shown sideways.
  second,portrait=self.image(2);image=Image.new('RGB',(30,20),'orange');exif=Image.Exif();exif[274]=6;image.save(portrait,format='JPEG',exif=exif)
  meta=inspect_file(portrait,'portrait.jpg')|{'id':second};(server.FILES/second/'source').write_bytes(portrait.read_bytes());server.json_write(server.FILES/second/'meta.json',meta)
  data=self.request(f'/api/files/{second}/editor',raw=True)
  with Image.open(BytesIO(data)) as rotated:self.assertEqual(rotated.size,(20,30))
 def test_edited_image_exports_all_formats_without_replacing_original(self):
  first,source=self.image(1);second,_=self.image(2);original=source.read_bytes()
  with self.assertRaises(HTTPError) as invalid:self.request('/api/jobs',{'files':[first,second],'tool':'image_edit','format':'png','options':{}})
  self.assertEqual(invalid.exception.code,400)
  for fmt in ['png','jpg','webp']:
   job=self.request('/api/jobs',{'files':[first],'tool':'image_edit','format':fmt,'options':{'quality':92}});_,completed=self.wait(job['id'],'completed');self.assertEqual(completed['label'],'تحرير الصور')
   output=history.result_path(job['id'],0);self.assertEqual(output.name,'original-1.'+fmt)
   with Image.open(output) as image:self.assertEqual(image.size,(30,20))
  self.assertEqual(source.read_bytes(),original);self.assertEqual(self.request('/api/activity')['summary']['completed'],3)
 def test_reset_requires_auth_blocks_live_jobs_and_preserves_results_and_history(self):
  fid,source=self.image(1)
  job=self.request('/api/jobs',{'files':[fid],'tool':'image','format':'jpg','options':{}});self.wait(job['id'],'completed')
  result=history.result_path(job['id'],0);output=result.read_bytes();original=source.read_bytes()
  unauth=Request(f'http://127.0.0.1:{self.http.server_port}/api/activity/reset',data=b'{}',headers={'Content-Type':'application/json'})
  with self.assertRaises(HTTPError) as forbidden:urlopen(unauth,timeout=5)
  self.assertEqual(forbidden.exception.code,403)
  pending=dict(id='f'*32,state='queued',created=time.time(),source='wheel',preparing=True,count=1,format='jpg',results=[])
  operations.record(pending)
  with self.assertRaises(HTTPError) as busy:self.request('/api/activity/reset',{})
  self.assertEqual(busy.exception.code,409);self.assertEqual(self.request('/api/activity')['summary']['completed'],1)
  operations.record(pending|{'state':'cancelled'})
  self.assertTrue(self.request('/api/activity/reset',{})['ok'])
  self.assertEqual(self.request('/api/activity')['summary']['total'],0)
  self.assertEqual(self.request('/api/jobs'),[])
  operations.import_previous_jobs(server.JOBS);history.import_previous_jobs(server.JOBS)
  self.assertEqual(self.request('/api/activity')['summary']['total'],0)
  self.assertEqual(len(self.request('/api/history')),1);self.assertEqual(result.read_bytes(),output);self.assertEqual(source.read_bytes(),original)
  self.assertEqual(len(self.request(f'/api/jobs/{job["id"]}/download/{result.name}',raw=True)),len(output))
  next_job=self.request('/api/jobs',{'files':[fid],'tool':'image','format':'jpg','options':{}});self.wait(next_job['id'],'completed')
  self.assertEqual(self.request('/api/activity')['summary']['completed'],1)
 def test_history_delete_requires_auth_persists_and_keeps_output_files(self):
  fid,source=self.image(1)
  job=self.request('/api/jobs',{'files':[fid],'tool':'image','format':'jpg','options':{}});self.wait(job['id'],'completed')
  result=history.result_path(job['id'],0);saved=result.read_bytes()
  unauth=Request(f'http://127.0.0.1:{self.http.server_port}/api/history/delete',data=b'{"all":true}',headers={'Content-Type':'application/json'})
  with self.assertRaises(HTTPError) as forbidden:urlopen(unauth,timeout=5)
  self.assertEqual(forbidden.exception.code,403)
  for invalid in ({'all':'true'},{'all':True,'ids':[job['id']]},{'ids':[]}):
   with self.assertRaises(HTTPError) as bad:self.request('/api/history/delete',invalid)
   self.assertEqual(bad.exception.code,400)
  self.assertEqual(self.request('/api/history/delete',{'ids':[job['id']]})['deleted'],1)
  history.import_previous_jobs(server.JOBS);self.assertEqual(self.request('/api/history'),[])
  self.assertEqual(result.read_bytes(),saved);self.assertTrue(source.is_file())
  self.assertEqual(self.request('/api/activity')['summary']['completed'],1)
  next_job=self.request('/api/jobs',{'files':[fid],'tool':'image','format':'jpg','options':{}});self.wait(next_job['id'],'completed')
  self.assertEqual(len(self.request('/api/history')),1)
  self.assertEqual(self.request('/api/history/delete',{'all':True})['deleted'],1)
  self.assertEqual(self.request('/api/history'),[]);self.assertEqual(result.read_bytes(),saved)
 def wait(self,identifier,state):
  end=time.monotonic()+10
  while time.monotonic()<end:
   value=self.request('/api/activity');job=next(job for job in value['jobs'] if job['id']==identifier)
   if job['state']==state:return value,job
   if job['state'] in ('failed','cancelled'):
    folder=server.JOBS/identifier;error=folder/'error.txt';process=server.jobs.get(identifier,{}).get('process')
    self.fail(f'Operation failed: {job}; exit={getattr(process,"returncode",None)}; diagnostic={error.read_text(encoding="utf-8") if error.exists() else "none"}')
   time.sleep(.03)
  self.fail(f'Operation did not reach {state}: {job}')
 def child(self,code,*arguments):
  return subprocess.Popen([sys.executable,'-X','utf8','-c',code,str(self.root),*map(str,arguments)],cwd=server.ROOT,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,encoding='utf-8',creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
 def test_real_ui_batch_and_wheel_child_count_once_and_download_after_owner_memory_clears(self):
  first,source=self.image(1);second,_=self.image(2)
  job=self.request('/api/jobs',{'files':[first,second],'tool':'images_pdf','format':'pdf','options':{}});self.wait(job['id'],'completed')
  code="""import sys,json
from pathlib import Path
from app import server,history,settings
from app.wheel_jobs import convert_drop
root=Path(sys.argv[1]);server.RUNTIME=root;server.FILES=root/'files';server.JOBS=root/'jobs';history.DATABASE=root/'history.sqlite3';settings.CONFIG=root/'preferences.json'
job=convert_drop([sys.argv[2]],{'tool':'image','format':'jpg'});print(json.dumps({'id':job['id']}))
"""
  child=self.child(code,source);stdout,stderr=child.communicate(timeout=15);self.assertEqual(child.returncode,0,stderr);wheel_id=json.loads(stdout)['id']
  for _ in range(3):
   value=self.request('/api/activity');self.assertEqual(value['summary'],dict(total=2,completed=2,active=0,failed=0,cancelled=0,inputs=3,results=2))
  wheel=next(job for job in value['jobs'] if job['id']==wheel_id);self.assertEqual(wheel['source'],'wheel');self.assertTrue(wheel['cacheAvailable'])
  server.jobs.clear();download=self.request(f"/api/jobs/{wheel_id}/download/{wheel['results'][0]['name']}",raw=True);self.assertTrue(download.startswith(b'\xff\xd8'))
  saved=[path for job in value['jobs'] for path in job['savedPaths']]
  self.request('/api/clear',{});after=self.request('/api/activity');self.assertEqual(after['summary']['completed'],2);self.assertTrue(all(not job['cacheAvailable'] for job in after['jobs']));self.assertTrue(all(Path(path).is_file() for path in saved))
 def test_failed_real_conversion_is_never_counted_completed(self):
  fid,_=self.image(1);job=self.request('/api/jobs',{'files':[fid],'tool':'image','format':'jpg','options':{'width':-1}})
  value,failed=self.wait(job['id'],'failed');self.assertEqual(value['summary']['completed'],0);self.assertEqual(value['summary']['failed'],1);self.assertEqual(failed['progress'],0)
 def test_remote_preparation_can_be_seen_cancelled_and_protects_cache(self):
  identifier='f'*32;ready=self.root/'ready'
  code="""import sys,os,time
from pathlib import Path
from app import server,history,operations
root=Path(sys.argv[1]);server.JOBS=root/'jobs';history.DATABASE=root/'history.sqlite3'
job={'id':'f'*32,'dir':server.JOBS/('f'*32),'state':'queued','preparing':True,'source':'wheel','label':'PNG to JPG','format':'jpg','count':1,'created':time.time(),'progress':0,'inputNames':['test.png']}
with operations.exclusive() as db:server.register_job(job,db)
(root/'ready').touch()
end=time.monotonic()+8
while not operations.cancel_requested(job) and time.monotonic()<end:time.sleep(.02)
server.finish_job(job,'cancelled')
"""
  child=self.child(code)
  try:
   end=time.monotonic()+5
   while not ready.exists() and time.monotonic()<end:time.sleep(.02)
   self.assertTrue(ready.exists());self.assertEqual(self.request('/api/activity')['summary']['active'],1)
   with self.assertRaises(HTTPError) as error:self.request('/api/clear',{})
   self.assertEqual(error.exception.code,409)
   self.request(f'/api/jobs/{identifier}/cancel',{});child.communicate(timeout=10);self.assertEqual(child.returncode,0)
   value,cancelled=self.wait(identifier,'cancelled');self.assertEqual(value['summary']['completed'],0);self.assertEqual(value['summary']['active'],0);self.assertEqual(value['summary']['cancelled'],1)
  finally:
   if child.poll() is None:child.kill();child.communicate()
