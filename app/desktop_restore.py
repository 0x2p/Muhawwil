"""Restore the owning WinForms/WebView window on its UI thread, without navigation."""
import json,os,time,threading
from pathlib import Path
from urllib.request import Request
from urllib.error import URLError
from .registry import ROOT

SESSION=ROOT/'.runtime'/'desktop-session.json'

def publish_session(port,token,path=None):
 path=Path(path or SESSION);path.parent.mkdir(parents=True,exist_ok=True)
 temporary=path.with_suffix('.tmp');temporary.write_text(json.dumps({'pid':os.getpid(),'port':port,'token':token}),encoding='utf-8');temporary.replace(path)

def remove_session(path=None):
 path=Path(path or SESSION)
 try:
  if json.loads(path.read_text(encoding='utf-8')).get('pid')==os.getpid():path.unlink(missing_ok=True)
 except (OSError,ValueError):pass

def request_restore(pid,path=None,attempts=8):
 """Called off the tray loop. Never target a stale session or use a proxy."""
 from urllib.request import build_opener,ProxyHandler
 opener=build_opener(ProxyHandler({}))
 for attempt in range(attempts):
  try:
   session=json.loads(Path(path or SESSION).read_text(encoding='utf-8'))
   if session.get('pid')==pid:
    port=int(session['port'])
    if not 1<=port<=65535:return False
    request=Request(f'http://127.0.0.1:{port}/api/window/restore',data=b'{}',headers={'Content-Type':'application/json','X-Muhawwil-Token':session['token']})
    with opener.open(request,timeout=1) as response:
     if json.loads(response.read()).get('ok'):return True
  except (OSError,ValueError,KeyError,URLError):pass
  if attempt+1<attempts:time.sleep(.12)
 return False

class DesktopRestore:
 def __init__(self,window,action=None,states=None):
  self.window=window;self.action=action;self.states=states;self.attached=False;self.was_minimized=False;self.restoring=False;self.last_state=None
  self.ready=threading.Event()
 def dispatch(self,callback):
  native=self.window.native
  if native is None or native.IsDisposed:return False
  if self.action is None:
   from System import Action
   self.action=Action
  native.BeginInvoke(self.action(callback));return True
 def attach(self):return self.dispatch(self._attach)
 def _attach(self):
  if self.attached:return
  if self.states is None:
   from System.Windows.Forms import FormWindowState
   self.states=FormWindowState
  native=self.window.native;self.last_state=self.states.Normal
  if native.WindowState!=self.states.Minimized:self.last_state=native.WindowState
  self.was_minimized=native.WindowState==self.states.Minimized
  native.Resize+=self.on_resize;self.attached=True;self.ready.set()
 def on_resize(self,sender,args):
  native=self.window.native;minimized=native.WindowState==self.states.Minimized
  if minimized:
   # WebView2 should be hidden while minimized and made visible after restoring.
   native.webview.Visible=False
  else:
   self.last_state=native.WindowState
   if self.was_minimized and not self.restoring:self.dispatch(self.repair_view)
  self.was_minimized=minimized
 def request(self):return self.dispatch(self.restore)
 def restore(self):
  self._attach();native=self.window.native
  if native.IsDisposed:return
  self.restoring=True
  try:
   if native.WindowState==self.states.Minimized:native.WindowState=self.last_state
   native.Show();native.BringToFront();self.repair_view();native.Activate()
  finally:self.restoring=False
 def repair_view(self):
  native=self.window.native
  if native.IsDisposed or native.WindowState==self.states.Minimized:return
  view=native.webview
  if view.IsDisposed:return
  # Changing visibility wakes the WebView compositor; keep its document and JS state.
  view.Visible=False;native.PerformLayout();view.Bounds=native.ClientRectangle;view.Visible=True
  view.Invalidate(True);view.Update();native.Invalidate(True);native.Update()
