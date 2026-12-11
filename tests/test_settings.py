import unittest, tempfile
from pathlib import Path
from unittest.mock import patch
from app import settings
from desktop import DesktopAPI
class SettingsTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[1]/'test-results');self.root=Path(self.temp.name);self.patch=patch.object(settings,'CONFIG',self.root/'preferences.json');self.patch.start()
 def tearDown(self):self.patch.stop();self.temp.cleanup()
 def test_persist_and_reload(self):
  target=self.root/'نتائج';self.assertTrue(DesktopAPI().save_settings(str(target))['ok']);self.assertEqual(DesktopAPI().get_settings()['outputDirectory'],str(target));self.assertTrue(target.is_dir())
 def test_relative_rejected(self):self.assertFalse(DesktopAPI().save_settings('relative')['ok'])
 def test_no_overwrite_and_output_survives(self):
  out=self.root/'out';out.mkdir();(out/'result.txt').write_text('original');jobdir=self.root/'job';(jobdir/'output').mkdir(parents=True);(jobdir/'output'/'result.txt').write_text('converted');job={'dir':jobdir,'saveDirectory':str(out),'results':[{'name':'result.txt'}]};saved=settings.export_results(job);self.assertEqual((out/'result.txt').read_text(),'original');self.assertEqual(Path(saved[0]).read_text(),'converted');self.assertNotEqual(Path(saved[0]).name,'result.txt')
 def test_conversion_saves_to_selected_folder(self):
  from PIL import Image
  from app.engines import inspect_file
  from app.server import run_job,json_write
  source=self.root/'source.png';Image.new('RGB',(40,30),'purple').save(source)
  folder=self.root/'task';folder.mkdir();destination=self.root/'saved'
  json_write(folder/'request.json',{'files':[inspect_file(source,source.name)|{'path':str(source)}],'tool':'image','format':'jpg','options':{}})
  job={'dir':folder,'state':'queued','saveDirectory':str(destination)};run_job(job)
  self.assertEqual(job['state'],'completed');self.assertEqual(len(job['savedPaths']),1)
  with Image.open(job['savedPaths'][0]) as image:self.assertEqual(image.format,'JPEG');self.assertEqual(image.size,(40,30))
if __name__=='__main__':unittest.main()
