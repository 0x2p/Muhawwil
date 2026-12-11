"""Manual clearing affects only app working copies; saved output/history survive."""
import json, os, tempfile, threading, time, unittest
from contextlib import ExitStack
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from unittest.mock import patch
from app import server,history

class RetentionTests(unittest.TestCase):
 def setUp(self):
  self.stack=ExitStack();self.addCleanup(self.stack.close)
  self.root=Path(self.stack.enter_context(tempfile.TemporaryDirectory(dir=server.ROOT/'test-results')))
  self.stack.enter_context(patch.object(history,'DATABASE',self.root/'ledger.sqlite3'))
  for name in ['files','jobs']:(self.root/name).mkdir()
  self.jobs={};self.jid='a'*32;self.fid='b'*32
  self.output=self.root/'jobs'/self.jid/'output';self.output.mkdir(parents=True)
  (self.output/'example.txt').write_bytes(b'converted')
  self.source=self.root/'files'/self.fid;self.source.mkdir();(self.source/'source').write_bytes(b'original copy')
  for path in [self.source,self.output.parent]:os.utime(path,(time.time()-86400*30,)*2)
  self.saved=self.root/'saved.txt';self.saved.write_bytes(b'saved')
  self.history=self.root/'history.sqlite3';self.history.write_bytes(b'persistent history')
  self.jobs[self.jid]={'id':self.jid,'dir':self.output.parent,'fileIds':[self.fid],'state':'completed','results':[{'name':'example.txt'}]}
  for key,value in [('FILES',self.root/'files'),('JOBS',self.root/'jobs'),('jobs',self.jobs)]:self.stack.enter_context(patch.object(server,key,value))
  self.http=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler)
  threading.Thread(target=self.http.serve_forever,daemon=True).start()
  self.addCleanup(self.close_server)
 def close_server(self):self.http.shutdown();self.http.server_close()
 def request(self,path,body=None):
  req=Request(f'http://127.0.0.1:{self.http.server_port}'+path,data=None if body is None else json.dumps(body).encode(),headers={'X-Muhawwil-Token':server.TOKEN,'Content-Type':'application/json'})
  with urlopen(req) as response:return response.read()
 def test_old_result_remains_downloadable_until_user_clears(self):
  self.assertEqual(self.request(f'/api/jobs/{self.jid}/download/example.txt'),b'converted')
  self.assertTrue(self.source.exists())
  self.request('/api/clear',{})
  self.assertFalse(self.source.exists());self.assertFalse(self.output.exists());self.assertFalse(self.jobs)
  self.assertEqual(self.saved.read_bytes(),b'saved');self.assertEqual(self.history.read_bytes(),b'persistent history')
 def test_manual_clear_refuses_active_conversion(self):
  self.jobs[self.jid]['state']='running'
  with self.assertRaises(HTTPError) as error:self.request('/api/clear',{})
  self.assertEqual(error.exception.code,409);self.assertTrue(self.source.exists());self.assertTrue(self.output.exists())
