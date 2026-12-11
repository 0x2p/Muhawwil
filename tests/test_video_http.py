import json,subprocess,tempfile,threading,time,unittest
from pathlib import Path
from unittest.mock import patch
from contextlib import ExitStack
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from app import registry,server,history,settings,operations
from app.engines import inspect_file
from app.extended import command,probe

@unittest.skipUnless(registry.FFMPEG,'FFmpeg unavailable')
class VideoHTTPTests(unittest.TestCase):
 def setUp(self):
  self.stack=ExitStack();self.addCleanup(self.stack.close);self.root=Path(self.stack.enter_context(tempfile.TemporaryDirectory(dir=registry.ROOT/'test-results')))
  for key,value in [('RUNTIME',self.root),('FILES',self.root/'files'),('JOBS',self.root/'jobs'),('jobs',{})]:self.stack.enter_context(patch.object(server,key,value))
  server.FILES.mkdir();server.JOBS.mkdir();self.stack.enter_context(patch.object(history,'DATABASE',self.root/'history.sqlite3'));self.stack.enter_context(patch.object(settings,'CONFIG',self.root/'preferences.json'));settings.save(str(self.root/'saved'))
  self.http=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler);self.http.daemon_threads=True;threading.Thread(target=self.http.serve_forever,daemon=True).start();self.addCleanup(self.close)
  self.fid='a'*32;self.folder=server.FILES/self.fid;self.folder.mkdir();self.source=self.folder/'source'
  command([registry.FFMPEG,'-v','error','-f','lavfi','-i','testsrc2=size=160x90:rate=30:duration=2','-f','lavfi','-i','sine=frequency=440:duration=2','-c:v','libx264','-preset','ultrafast','-c:a','aac','-f','mp4','-y',self.source],30)
  self.original=self.source.read_bytes();server.json_write(self.folder/'meta.json',inspect_file(self.source,'demo.mp4')|dict(id=self.fid))
 def close(self):server.shutdown_jobs();self.http.shutdown();self.http.server_close()
 def request(self,path,body=None,headers=None,auth=True,method=None):
  head={'X-Muhawwil-Token':server.TOKEN} if auth else {};head.update(headers or {})
  if body is not None:head['Content-Type']='application/json'
  return urlopen(Request(f'http://127.0.0.1:{self.http.server_port}'+path,data=None if body is None else json.dumps(body).encode(),headers=head,method=method),timeout=25)
 def api(self,path,body=None):
  with self.request(path,body) as response:return json.loads(response.read())
 def test_preview_cache_range_requests_are_scoped_read_only_and_authenticated(self):
  with self.assertRaises(HTTPError) as forbidden:self.request('/api/video-preview',{'id':self.fid},auth=False)
  self.assertEqual(forbidden.exception.code,403)
  preview=self.api('/api/video-preview',{'id':self.fid});self.assertEqual((preview['width'],preview['height']),(160,90));url=preview['url'];data=(self.folder/'video-preview.mp4').read_bytes();before=(self.folder/'video-preview.mp4').stat().st_mtime_ns
  self.assertNotIn(server.TOKEN,url);self.assertEqual(preview,self.api('/api/video-preview',{'id':self.fid}));self.assertEqual(before,(self.folder/'video-preview.mp4').stat().st_mtime_ns)
  with self.assertRaises(HTTPError) as forbidden:self.request(f'/api/files/{self.fid}/video',auth=False)
  self.assertEqual(forbidden.exception.code,403)
  for value,expected in [('bytes=0-99',data[:100]),('bytes=100-',data[100:]),('bytes=-32',data[-32:])]:
   with self.request(url,headers={'Range':value},auth=False) as response:self.assertEqual(response.status,206);self.assertEqual(response.read(),expected);self.assertEqual(response.headers['Accept-Ranges'],'bytes')
  for value in ['bytes=99999999-','bytes=1-0','bytes=-0','bytes=0-1,3-4']:
   with self.assertRaises(HTTPError) as invalid:self.request(url,headers={'Range':value},auth=False)
   self.assertEqual(invalid.exception.code,416);self.assertEqual(invalid.exception.headers['Content-Range'],f'bytes */{len(data)}')
  with self.request(url,method='HEAD',auth=False) as response:self.assertEqual(response.read(),b'');self.assertEqual(int(response.headers['Content-Length']),len(data))
  with self.assertRaises(HTTPError) as forged:self.request(url.replace(self.fid,'b'*32),auth=False)
  self.assertEqual(forged.exception.code,403)
  with patch.object(server,'TOKEN','different-session'):
   with self.assertRaises(HTTPError) as stale:self.request(url,auth=False)
   self.assertEqual(stale.exception.code,403)
  self.assertEqual(self.api('/api/activity')['summary']['total'],0);self.assertEqual(self.api('/api/history'),[]);self.assertEqual(self.source.read_bytes(),self.original)
 def test_job_saves_parts_with_history_and_actual_output_counts(self):
  clip=dict(fileId=self.fid,start=0,end=1,speed=1,crop=dict(x=0,y=0,w=1,h=1),audio='normal',volume=100)
  job=self.api('/api/jobs',dict(files=[self.fid],tool='video_edit',format='mp4',options=dict(mode='parts',clips=[clip,clip|dict(start=1,end=2,audio='mute')])));deadline=time.monotonic()+30
  while time.monotonic()<deadline:
   activity=self.api('/api/activity');result=next(j for j in activity['jobs'] if j['id']==job['id'])
   if result['state'] not in operations.ACTIVE:break
   time.sleep(.15)
  self.assertEqual(result['state'],'completed',result);self.assertEqual(result['progress'],100);self.assertEqual(result['count'],1);self.assertEqual(result['resultCount'],2);self.assertEqual(result['label'],'تحرير الفيديو');self.assertEqual(activity['summary']['completed'],1)
  saved=self.api('/api/history')[0];self.assertEqual([p['name'] for p in result['results']],['demo-part-1.mp4','demo-part-2.mp4']);self.assertEqual(len(saved['savedPaths']),2)
  for path in saved['savedPaths']:self.assertAlmostEqual(float(probe(path)['format']['duration']),1,delta=.04)
  with self.request(f"/api/jobs/{job['id']}/bundle") as response:self.assertTrue(response.read().startswith(b'PK'))
  self.assertEqual(self.source.read_bytes(),self.original)
 def test_invalid_previews_are_rejected(self):
  for body in [{'id':'../source'},{'id':'b'*32},{}]:
   with self.assertRaises(HTTPError) as invalid:self.api('/api/video-preview',body)
   self.assertIn(invalid.exception.code,[400,404])
  meta=server.json_read(self.folder/'meta.json');server.json_write(self.folder/'meta.json',meta|dict(format='png'))
  with self.assertRaises(HTTPError) as invalid:self.api('/api/video-preview',{'id':self.fid})
  self.assertEqual(invalid.exception.code,400)
