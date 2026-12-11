import json,os,queue,tempfile,threading,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from app.desktop_restore import DesktopRestore,publish_session,remove_session,request_restore
from app import server
from desktop import DesktopHandler

class Hook(list):
 def __iadd__(self,handler):self.append(handler);return self

class RestoreTests(unittest.TestCase):
 def controller(self,state='normal'):
  states=SimpleNamespace(Normal='normal',Minimized='minimized',Maximized='maximized')
  view=SimpleNamespace(IsDisposed=False,Visible=True,Bounds=None,Invalidate=Mock(),Update=Mock())
  form=SimpleNamespace(IsDisposed=False,WindowState=state,webview=view,ClientRectangle=(0,0,1180,780),Resize=Hook(),PerformLayout=Mock(),Show=Mock(),BringToFront=Mock(),Activate=Mock(),Invalidate=Mock(),Update=Mock())
  pending=[];form.BeginInvoke=lambda callback:pending.append(callback)
  window=SimpleNamespace(native=form,load_url=Mock())
  controller=DesktopRestore(window,lambda callback:callback,states);controller.attach();pending.pop(0)()
  return controller,form,view,pending,window
 def test_tray_restore_is_marshaled_and_preserves_maximized_window_without_reload(self):
  control,form,view,pending,window=self.controller('maximized')
  form.WindowState='minimized';control.on_resize(None,None);self.assertFalse(view.Visible)
  self.assertTrue(control.request());self.assertEqual(form.WindowState,'minimized');pending.pop(0)()
  self.assertEqual(form.WindowState,'maximized');self.assertTrue(view.Visible);self.assertEqual(view.Bounds,form.ClientRectangle)
  form.Activate.assert_called_once();view.Invalidate.assert_called_once_with(True);window.load_url.assert_not_called()
 def test_taskbar_restore_repairs_view_after_minimize(self):
  control,form,view,pending,_=self.controller()
  form.WindowState='minimized';control.on_resize(None,None)
  form.WindowState='normal';control.on_resize(None,None);self.assertFalse(view.Visible)
  pending.pop(0)();self.assertTrue(view.Visible);self.assertEqual(view.Bounds,form.ClientRectangle)
 def test_already_visible_maximized_window_keeps_size_and_disposed_is_rejected(self):
  control,form,view,pending,_=self.controller('maximized');control.request();pending.pop(0)();self.assertEqual(form.WindowState,'maximized')
  form.IsDisposed=True;self.assertFalse(control.request());self.assertFalse(pending)
 def test_existing_ui_open_uses_restore_channel_instead_of_external_showwindow(self):
  from app.desktop_wheel import Wheel
  wheel=Wheel.__new__(Wheel);wheel.ui_process=Mock(pid=123);wheel.ui_process.poll.return_value=None;wheel.user=Mock();wheel.events=queue.Queue()
  with patch('app.desktop_wheel.threading.Thread') as thread,patch('app.desktop_restore.request_restore',return_value=True) as restore,patch('app.desktop_wheel.subprocess.Popen') as spawn:
   thread.return_value.start.side_effect=lambda:thread.call_args.kwargs['target'](*thread.call_args.kwargs['args'])
   wheel.open_ui();restore.assert_called_once_with(123);spawn.assert_not_called();wheel.user.ShowWindow.assert_not_called();self.assertFalse(wheel.restoring_ui)

class RestoreChannelTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory(dir=server.ROOT/'test-results');self.addCleanup(self.temp.cleanup);self.path=Path(self.temp.name)/'session.json'
  self.http=server.ThreadingHTTPServer(('127.0.0.1',0),DesktopHandler);self.http.restore=Mock();self.http.restore.request.return_value=True
  threading.Thread(target=self.http.serve_forever,daemon=True).start();self.addCleanup(self.close)
  publish_session(self.http.server_port,server.TOKEN,self.path)
 def close(self):self.http.shutdown();self.http.server_close()
 def test_current_pid_restores_and_stale_pid_is_rejected(self):
  self.assertFalse(request_restore(os.getpid()+1,self.path,attempts=1));self.http.restore.request.assert_not_called()
  self.assertTrue(request_restore(os.getpid(),self.path,attempts=1));self.http.restore.request.assert_called_once()
 def test_restore_requires_session_token(self):
  request=Request(f'http://127.0.0.1:{self.http.server_port}/api/window/restore',data=b'{}',headers={'Content-Type':'application/json'})
  with self.assertRaises(HTTPError) as error:urlopen(request)
  self.assertEqual(error.exception.code,403);self.http.restore.request.assert_not_called()
 def test_cleanup_does_not_remove_another_process_session(self):
  value=json.loads(self.path.read_text());value['pid']+=1;self.path.write_text(json.dumps(value));remove_session(self.path);self.assertTrue(self.path.exists())
  publish_session(self.http.server_port,server.TOKEN,self.path);remove_session(self.path);self.assertFalse(self.path.exists())
