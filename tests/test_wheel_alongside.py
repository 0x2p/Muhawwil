import tempfile,unittest
from pathlib import Path
from unittest.mock import Mock,patch
from PIL import Image
from pypdf import PdfWriter
from app import settings,server,history,operations,shell_files
from app.wheel_jobs import convert_drop
from app.registry import ROOT

class WheelAlongsideTests(unittest.TestCase):
 def setUp(self):
  self.temporary=tempfile.TemporaryDirectory(dir=ROOT/'test-results');self.addCleanup(self.temporary.cleanup);self.root=Path(self.temporary.name)
  self.desktop=self.root/'Desktop';self.desktop.mkdir();runtime=self.root/'runtime';runtime.mkdir()
  self.patches=[patch.object(settings,'CONFIG',self.root/'prefs.json'),patch.object(history,'DATABASE',self.root/'history.sqlite3'),patch.multiple(server,RUNTIME=runtime,FILES=runtime/'files',JOBS=runtime/'jobs',jobs={})]
  for item in self.patches:item.start();self.addCleanup(item.stop)
  server.FILES.mkdir();server.JOBS.mkdir();settings.save(str(self.root/'Configured'))
  self.preferences=settings.CONFIG.read_bytes()
 def image(self,name='صورة.png',folder=None):
  path=(folder or self.desktop)/name;Image.new('RGB',(40,30),'purple').save(path);return path
 def test_desktop_result_is_beside_source_with_original_name_and_history(self):
  source=self.image();original=source.read_bytes()
  def shell_notice(paths):self.assertTrue(all(Path(value).is_file() for value in paths))
  with patch('app.wheel_jobs.notify_created',side_effect=shell_notice) as notice:
   job=convert_drop([str(source)],{'tool':'image','format':'jpg'})
  result=Path(job['savedPaths'][0]);self.assertEqual(result,self.desktop/'صورة.jpg');self.assertEqual(source.read_bytes(),original)
  self.assertEqual(history.entries()[0]['savedPaths'],[str(result)]);self.assertEqual(operations.get(job['id'])['state'],'completed')
  self.assertEqual(list((self.root/'Configured').iterdir()),[]);self.assertEqual(settings.CONFIG.read_bytes(),self.preferences);notice.assert_called_once_with(job['savedPaths'])
 def test_existing_destination_is_preserved(self):
  source=self.image();existing=self.desktop/'صورة.jpg';existing.write_bytes(b'keep')
  with patch('app.wheel_jobs.notify_created'):job=convert_drop([str(source)],{'tool':'image','format':'jpg'})
  self.assertEqual(Path(job['savedPaths'][0]),self.desktop/'صورة (1).jpg');self.assertEqual(existing.read_bytes(),b'keep')
 def test_batch_images_stay_in_same_source_folder(self):
  sources=[self.image('one.png'),self.image('two.png')]
  with patch('app.wheel_jobs.notify_created'):job=convert_drop(list(map(str,sources)),{'tool':'image','format':'webp'})
  self.assertEqual({Path(value) for value in job['savedPaths']},{self.desktop/'one.webp',self.desktop/'two.webp'})
 def test_multiple_pdf_page_results_stay_beside_pdf(self):
  source=self.desktop/'كتاب.pdf';writer=PdfWriter();writer.add_blank_page(100,120);writer.add_blank_page(100,120);writer.write(source)
  original=source.read_bytes()
  with patch('app.wheel_jobs.notify_created'):job=convert_drop([str(source)],{'tool':'pdf_images','format':'png'})
  self.assertEqual(len(job['savedPaths']),2);self.assertTrue(all(Path(value).parent==source.parent for value in job['savedPaths']));self.assertEqual(source.read_bytes(),original)
 def test_combined_output_uses_first_source_folder(self):
  other=self.root/'Other';other.mkdir();sources=[self.image('one.png'),self.image('two.png',other)]
  with patch('app.wheel_jobs.notify_created'):job=convert_drop(list(map(str,sources)),{'tool':'images_pdf','format':'pdf'})
  self.assertEqual(Path(job['savedPaths'][0]),self.desktop/'one.pdf')
 def test_save_failure_is_failed_and_does_not_report_success(self):
  source=self.image();messages=[]
  with patch('app.settings.export_results',side_effect=PermissionError('test denied')),patch('app.wheel_jobs.notify_created') as notice:
   with self.assertRaisesRegex(ValueError,'تعذّر حفظ الملف بجانب الأصل'):convert_drop([str(source)],{'tool':'image','format':'jpg'},messages.append)
  self.assertEqual(history.entries(),[]);self.assertEqual(operations.activity(server.JOBS)['summary']['failed'],1);notice.assert_not_called();self.assertFalse(any('اكتمل' in value for value in messages))

class ShellNotificationTests(unittest.TestCase):
 def test_created_paths_and_unique_parent_refresh_are_wide_and_nonblocking(self):
  callback=Mock();shell=Mock(SHChangeNotify=callback)
  paths=[str(ROOT/'test-results'/'صورة.jpg'),str(ROOT/'test-results'/'two.jpg')]
  with patch.object(shell_files.C,'WinDLL',return_value=shell):shell_files.notify_created(paths)
  self.assertEqual(callback.call_count,3)
  self.assertEqual(callback.call_args_list[0].args,(2,0x3005,paths[0],None));self.assertEqual(callback.call_args_list[-1].args,(0x1000,0x3005,str(ROOT/'test-results'),None))
 def test_shell_error_does_not_turn_saved_file_into_failed_conversion(self):
  with patch.object(shell_files.C,'WinDLL',side_effect=OSError('test unavailable')):shell_files.notify_created(['test.jpg'])

if __name__=='__main__':unittest.main()
