import ast,json,subprocess,sys,tempfile,unittest,shutil
from pathlib import Path
from unittest.mock import patch,Mock
from app import startup,settings
from desktop import DesktopAPI

class Key:
 def __init__(self,path):self.path=path
 def __enter__(self):return self
 def __exit__(self,*args):pass
class Registry:
 HKEY_CURRENT_USER=1;KEY_READ=1;KEY_SET_VALUE=2;REG_SZ=1;REG_BINARY=3
 def __init__(self):self.values={}
 def OpenKey(self,hive,path,*args):
  if path not in self.values:raise FileNotFoundError()
  return Key(path)
 def QueryValueEx(self,key,name):
  try:return self.values[key.path][name]
  except KeyError:raise FileNotFoundError()
 def DeleteValue(self,key,name):
  try:del self.values[key.path][name]
  except KeyError:raise FileNotFoundError()

class StartupTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory(dir=startup.ROOT/'test-results');self.folder=Path(self.temp.name);self.link=self.folder/'Muhawwil.lnk'
  (self.folder/'desktop.py').write_text('# test bootstrap',encoding='utf-8');(self.folder/'.runtime').mkdir();(self.folder/'.runtime/startup-launcher.txt').write_text('test-brand',encoding='utf-8');self.real_root=startup.ROOT
  self.registry=Registry();self.patches=[patch.object(startup,'ROOT',self.folder),patch.object(startup,'launcher_stamp',return_value='test-brand'),patch.object(startup,'winreg',self.registry),patch.object(startup,'shortcut_path',return_value=self.link),patch.object(startup,'write_shortcut',side_effect=lambda path:path.write_bytes(b'test-shortcut'))]
  for item in self.patches:item.start()
 def tearDown(self):
  for item in reversed(self.patches):item.stop()
  self.temp.cleanup()
 def legacy(self,blocked=False):
  self.registry.values[startup.RUN]={'Muhawwil':('old-background.exe',1),'Other':('other.exe',1)}
  if blocked:self.registry.values[startup.APPROVED]={'Muhawwil':((3).to_bytes(4,'little')+bytes(8),3)}
 def test_default_off_read_has_no_side_effect(self):
  self.assertFalse(startup.state()['startupEnabled']);self.assertEqual(self.registry.values,{});self.assertFalse(self.link.exists())
 def test_enable_uses_named_shortcut_and_removes_legacy_duplicate(self):
  self.legacy();self.assertTrue(startup.set_enabled(True)['startupEnabled']);self.assertTrue(self.link.is_file());self.assertFalse(startup.legacy_registered())
  self.assertEqual(self.registry.values[startup.RUN],{'Other':('other.exe',1)})
 def test_disable_is_idempotent_and_preserves_other_apps(self):
  other=self.folder/'Other.lnk';other.write_bytes(b'other');self.legacy()
  self.registry.values[startup.FOLDER_APPROVED]={'Other.lnk':(b'other',3)}
  startup.set_enabled(True);startup.set_enabled(False);startup.set_enabled(False)
  self.assertFalse(self.link.exists());self.assertEqual(other.read_bytes(),b'other');self.assertEqual(self.registry.values[startup.FOLDER_APPROVED],{'Other.lnk':(b'other',3)})
 def test_windows_disabled_shortcut_is_off_until_explicit_enable(self):
  startup.set_enabled(True);self.registry.values[startup.FOLDER_APPROVED]={'Muhawwil.lnk':((3).to_bytes(4,'little')+bytes(8),3)}
  state=startup.state();self.assertTrue(state['startupRegistered']);self.assertFalse(state['startupEnabled']);self.assertTrue(state['startupDisabledByWindows'])
  startup.migrate();self.assertFalse(startup.state()['startupEnabled'])
  self.assertTrue(startup.set_enabled(True)['startupEnabled'])
 def test_enabled_legacy_migrates_once(self):
  self.legacy();startup.migrate();self.assertTrue(startup.state()['startupEnabled']);self.assertFalse(startup.legacy_registered());startup.write_shortcut.assert_called_once()
  startup.migrate();startup.write_shortcut.assert_called_once()
 def test_disabled_legacy_never_migrates_or_reenables_implicitly(self):
  self.legacy(True);startup.migrate();startup.write_shortcut.assert_not_called();self.assertFalse(startup.state()['startupEnabled'])
 def test_existing_disabled_link_wins_over_duplicate_legacy(self):
  self.legacy();self.link.write_bytes(b'existing');self.registry.values[startup.FOLDER_APPROVED]={'Muhawwil.lnk':((3).to_bytes(4,'little'),3)}
  startup.migrate();self.assertFalse(startup.legacy_registered());self.assertFalse(startup.state()['startupEnabled']);startup.write_shortcut.assert_not_called()
 def test_failed_shortcut_creation_preserves_existing_legacy(self):
  self.legacy();startup.write_shortcut.side_effect=OSError('test failure')
  with self.assertRaises(OSError):startup.set_enabled(True)
  self.assertTrue(startup.legacy_registered());self.assertFalse(self.link.exists())
 def test_invalid_flag_has_no_side_effect(self):
  for value in [1,0,'true',None]:
   with self.assertRaises(ValueError):startup.set_enabled(value)
  startup.write_shortcut.assert_not_called();self.assertEqual(self.registry.values,{})
 def test_save_optional_parameter_and_reload(self):
  with patch.object(settings,'CONFIG',self.folder/'prefs.json'):
   result=DesktopAPI().save_settings(str(self.folder),'F8');self.assertTrue(result['ok']);self.assertFalse(result['settings']['startupEnabled']);startup.write_shortcut.assert_not_called()
   result=DesktopAPI().save_settings(str(self.folder),'F8',True);self.assertTrue(result['ok']);self.assertTrue(DesktopAPI().get_settings()['startupEnabled']);self.assertEqual(result['settings']['wheelShortcut'],'F8')
   self.assertTrue(DesktopAPI().save_settings(str(self.folder),'F8',False)['ok']);self.assertFalse(DesktopAPI().get_settings()['startupEnabled'])
 def test_background_entry_does_not_open_gui_and_manual_entry_does(self):
  tree=ast.parse((self.real_root/'desktop.py').read_text(encoding='utf-8'));entry=compile(ast.Module(body=[tree.body[-1]],type_ignores=[]),'desktop-entry','exec')
  import os
  for flags,should_open in [(['--background'],False),([],True)]:
   with patch.object(sys,'argv',['desktop.py']+flags),patch('app.desktop_wheel.main') as background:
    exec(entry,{'__name__':'__main__','os':os,'sys':sys,'main':Mock()});background.assert_called_once();self.assertEqual('--open-ui' in sys.argv,should_open)

 def test_identity_upgrade_is_once_and_preserves_windows_disabled_choice(self):
  self.link.write_bytes(b'old-python-target')
  (self.folder/'.runtime/startup-launcher.txt').write_text('old-brand',encoding='utf-8')
  self.registry.values[startup.FOLDER_APPROVED]={'Muhawwil.lnk':((3).to_bytes(4,'little'),3)}
  startup.migrate();startup.write_shortcut.assert_called_once_with(self.link)
  self.assertEqual((self.folder/'.runtime/startup-launcher.txt').read_text(encoding='utf-8'),'test-brand')
  self.assertFalse(startup.state()['startupEnabled'])
  startup.migrate();startup.write_shortcut.assert_called_once()

class NativeShortcutTests(unittest.TestCase):
 def test_real_shell_link_has_name_icon_arguments_and_working_directory(self):
  with tempfile.TemporaryDirectory(dir=startup.ROOT/'test-results') as folder:
   test_root=Path(folder)/'app';(test_root/'public').mkdir(parents=True)
   for relative in ['desktop.py','Muhawwil.exe','public/Muhawwil.ico']:shutil.copyfile(startup.ROOT/relative,test_root/relative)
   root_patch=patch.object(startup,'ROOT',test_root);root_patch.start();self.addCleanup(root_patch.stop)
   link=Path(folder)/'Muhawwil.lnk';startup.write_shortcut(link)
   script=r"""$entry=[Console]::In.ReadToEnd() | ConvertFrom-Json
   $link=(New-Object -ComObject WScript.Shell).CreateShortcut($entry.path)
   [Console]::OutputEncoding=[System.Text.UTF8Encoding]::new()
   @{target=$link.TargetPath;arguments=$link.Arguments;directory=$link.WorkingDirectory;icon=$link.IconLocation;name=$link.Description} | ConvertTo-Json -Compress"""
   powershell=Path(__import__('os').environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
   result=subprocess.run([str(powershell),'-NoProfile','-NonInteractive','-STA','-Command',script],input=json.dumps(dict(path=str(link))),text=True,encoding='utf-8',capture_output=True,check=True,timeout=15,creationflags=subprocess.CREATE_NO_WINDOW)
   value=json.loads(result.stdout);executable,desktop=startup.launch_parts()
   self.assertEqual(Path(value['target']),startup.ROOT/'Muhawwil.exe');self.assertEqual(value['arguments'],'--background')
   self.assertEqual(Path(value['directory']),startup.ROOT);self.assertIn('Muhawwil.ico',value['icon']);self.assertEqual(value['name'],'Muhawwil');self.assertNotIn('--open-ui',value['arguments'])

if __name__=='__main__':unittest.main()
