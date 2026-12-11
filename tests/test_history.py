import unittest,tempfile,json
from pathlib import Path
from unittest.mock import patch
from app import history
from app.engines import inspect_file,convert
from PIL import Image
class HistoryNamingTests(unittest.TestCase):
 def setUp(self):
  root=Path(__file__).resolve().parents[1]/'test-results';root.mkdir(exist_ok=True)
  self.temp=tempfile.TemporaryDirectory(dir=root);self.root=Path(self.temp.name);self.dbpatch=patch.object(history,'DATABASE',self.root/'history.sqlite3');self.dbpatch.start()
 def tearDown(self):self.dbpatch.stop();self.temp.cleanup()
 def job(self):
  output=self.root/'صورة.jpg';output.write_bytes(b'test')
  return {'id':'a'*32,'state':'completed','label':'تحويل الصور','format':'jpg','count':1,'created':123,'inputNames':['صورة.png'],'savedPaths':[str(output)],'results':[{'name':'صورة.jpg','size':4}],'saveDirectory':str(self.root)}
 def test_history_survives_connections_and_updates(self):
  job=self.job();history.record(job);history.record(job);rows=history.entries();self.assertEqual(len(rows),1);self.assertEqual(rows[0]['inputNames'],['صورة.png']);self.assertEqual(history.result_path(job['id'],0),Path(job['savedPaths'][0]))
 def test_missing_and_invalid_results(self):
  job=self.job();history.record(job)
  with self.assertRaises(ValueError):history.result_path(job['id'],-1)
  with self.assertRaises(ValueError):history.result_path('unknown',0)
  Path(job['savedPaths'][0]).unlink()
  with self.assertRaises(ValueError):history.result_path(job['id'],0)
 def test_visible_history_keeps_name_but_hides_missing_path_and_restores_it(self):
  job=self.job();history.record(job);path=Path(job['savedPaths'][0])
  self.assertEqual(len(history.entries(check_paths=True)),1)
  path.unlink();self.assertIsNone(history.entries(check_paths=True)[0]['displayResults'][0]['path'])
  self.assertEqual(len(history.entries()),1)
  path.write_bytes(b'restored');self.assertEqual(len(history.entries(check_paths=True)),1)
 def test_visible_history_omits_moved_files_and_directories_from_paths(self):
  job=self.job();history.record(job);path=Path(job['savedPaths'][0]);moved=self.root/'moved.jpg';path.rename(moved)
  self.assertIsNone(history.entries(check_paths=True)[0]['displayResults'][0]['path'])
  path.mkdir();self.assertIsNone(history.entries(check_paths=True)[0]['displayResults'][0]['path'])
  self.assertEqual(moved.read_bytes(),b'test')
 def test_partial_batch_preserves_open_indexes_and_keeps_unsaved_names(self):
  job=self.job();other=self.root/'second.jpg';other.write_bytes(b'second')
  job['savedPaths'].append(str(other));job['results'].append({'name':other.name,'size':6});history.record(job)
  Path(job['savedPaths'][0]).unlink();item=history.entries(check_paths=True)[0]
  self.assertEqual(item['savedPaths'],[str(other)]);self.assertEqual(item['savedPathIndices'],[1])
  self.assertEqual(item['results'],job['results']);self.assertIsNone(item['displayResults'][0]['path']);self.assertEqual(history.result_path(item['id'],item['savedPathIndices'][0]),other)
  history.record(job|{'id':'b'*32,'savedPaths':[]})
  self.assertEqual(len(history.entries(check_paths=True)),2);self.assertEqual(len(history.entries()),2)
 def test_unfinished_not_recorded(self):
  job=self.job();job['state']='cancelled';history.record(job);self.assertEqual(history.entries(),[])
 def test_remove_selected_is_persistent_and_keeps_files_and_operation_results(self):
  from app import operations
  job=self.job();history.record(job);operations.record(job)
  self.assertEqual(history.remove([job['id'],job['id']]),1);self.assertEqual(history.entries(),[])
  history.record(job);self.assertEqual(history.entries(),[])
  cache=self.root/'jobs';folder=cache/job['id'];folder.mkdir(parents=True)
  (folder/'status.json').write_text(json.dumps({'state':'completed','results':job['results']}))
  (folder/'request.json').write_text(json.dumps({'tool':'image','format':'jpg','files':[]}))
  history.import_previous_jobs(cache);self.assertEqual(history.entries(),[])
  self.assertEqual(Path(job['savedPaths'][0]).read_bytes(),b'test')
  self.assertEqual(history.result_path(job['id'],0,from_operations=True),Path(job['savedPaths'][0]))
  self.assertEqual(operations.activity(cache)['summary']['completed'],1)
 def test_clear_all_history_does_not_hide_new_conversions(self):
  first=self.job();second=first|{'id':'b'*32};history.record(first);history.record(second)
  self.assertEqual(history.remove(all_entries=True),2);self.assertEqual(history.remove(all_entries=True),0)
  history.record(first);history.record(second);self.assertEqual(history.entries(),[])
  history.record(first|{'id':'c'*32});self.assertEqual(len(history.entries()),1)
  self.assertTrue(Path(first['savedPaths'][0]).is_file())
 def test_history_removal_validates_selection(self):
  history.record(self.job())
  for values in (None,[],['bad'],[None],'all'):
   with self.assertRaises(ValueError):history.remove(values)
  self.assertEqual(history.remove(['d'*32]),0);self.assertEqual(len(history.entries()),1)
 def test_original_name_images_pdf_and_pdf_operations(self):
  source=self.root/'اسم الملف.png';Image.new('RGB',(30,20),'white').save(source);file=inspect_file(source,source.name)|{'path':str(source)}
  pdf=convert([file],'images_pdf','pdf',{},self.root/'pdf')[0][0];self.assertEqual(pdf.name,'اسم الملف.pdf')
  meta=inspect_file(pdf,pdf.name)|{'path':str(pdf)}
  for tool in ['pdf_pages','pdf_compress','pdf_merge']:
   result=convert([meta],tool,'pdf',{},self.root/tool)[0][0];self.assertEqual(result.name,'اسم الملف.pdf')
  archive=convert([file],'archive_pack','zip',{},self.root/'zip')[0][0];self.assertEqual(archive.name,'اسم الملف.zip')
if __name__=='__main__':unittest.main()
