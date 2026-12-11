import tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
from app import settings,history,server,folder_archive
from app.engines import convert,ConversionError
from app.wheel_jobs import convert_drop
from app.registry import ROOT

class FolderZipTests(unittest.TestCase):
 def setUp(self):
  self.temporary=tempfile.TemporaryDirectory(dir=ROOT/'test-results');self.addCleanup(self.temporary.cleanup);self.root=Path(self.temporary.name)
 def test_native_folder_pipeline_preserves_tree_empty_files_originals_and_history(self):
  source=self.root/'صور.الرحلة';source.mkdir();nested=source/'داخل';nested.mkdir();(source/'فارغ').mkdir()
  (source/'zero.txt').touch();(nested/'صورة.bin').write_bytes(bytes(range(256)))
  before={p.relative_to(source).as_posix():p.read_bytes() for p in source.rglob('*') if p.is_file()}
  with patch.object(settings,'CONFIG',self.root/'prefs.json'),patch.object(history,'DATABASE',self.root/'history.sqlite3'),patch.object(server,'FILES',self.root/'files'),patch.object(server,'JOBS',self.root/'jobs'):
   server.FILES.mkdir();server.JOBS.mkdir();settings.save(str(self.root/'saved'))
   (self.root/'صور.الرحلة.zip').write_bytes(b'existing')
   job=convert_drop([str(source)],{'tool':'archive_pack','format':'zip'})
   self.addCleanup(server.jobs.pop,job['id'],None)
   self.assertEqual(job['state'],'completed');self.assertEqual(job['label'],'FOLDER to ZIP')
   result=Path(job['savedPaths'][0]);self.assertEqual(result.parent,source.parent);self.assertEqual(result.name,'صور.الرحلة (1).zip')
   self.assertEqual((self.root/'صور.الرحلة.zip').read_bytes(),b'existing')
   with zipfile.ZipFile(result) as archive:
    self.assertIsNone(archive.testzip());self.assertIn('صور.الرحلة/فارغ/',archive.namelist())
    for name,data in before.items():self.assertEqual(archive.read('صور.الرحلة/'+name),data)
   after={p.relative_to(source).as_posix():p.read_bytes() for p in source.rglob('*') if p.is_file()}
   self.assertEqual(before,after);self.assertEqual(history.entries()[0]['inputNames'],['صور.الرحلة'])
 def test_limits_reject_oversized_or_excessive_folder_contents(self):
  source=self.root/'source';source.mkdir();(source/'one.bin').write_bytes(b'x'*9)
  meta={'path':str(source),'name':'source','format':'folder','size':0}
  with patch.object(folder_archive,'MAX_FILE',8):
   with self.assertRaises(ConversionError):convert([meta],'archive_pack','zip',{},self.root/'task'/'output')
  for index in range(4):(source/f'{index}.txt').touch()
  with patch.object(folder_archive,'MAX_ENTRIES',3):
   with self.assertRaises(ConversionError):convert([meta],'archive_pack','zip',{},self.root/'task2'/'output')
 def test_links_are_skipped_instead_of_archiving_their_targets(self):
  source=self.root/'source';source.mkdir();(source/'kept.txt').write_text('keep');(source/'link').mkdir();(source/'link'/'private.txt').write_text('skip')
  original=folder_archive.linked
  with patch.object(folder_archive,'linked',side_effect=lambda path:path.name=='link' or original(path)):
   results,notes=convert([{'path':str(source),'name':'source','format':'folder','size':0}],'archive_pack','zip',{},self.root/'task'/'output')
  with zipfile.ZipFile(results[0]) as archive:self.assertEqual({n for n in archive.namelist() if not n.endswith('/')},{'source/kept.txt'})
  self.assertTrue(notes)
