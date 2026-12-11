"""Native tray controller: queue events into Tk instead of subclassing its window."""
import ctypes as C,queue
from ctypes import wintypes as W
from .wheel_ole import GUID
LRESULT=C.c_ssize_t;WPARAM=C.c_size_t;LPARAM=C.c_ssize_t
WNDPROC=C.WINFUNCTYPE(LRESULT,W.HWND,W.UINT,WPARAM,LPARAM)
WM_TRAY=0x8001;WM_OPEN=0x8002
class WNDCLASS(C.Structure):
 _fields_=[('style',W.UINT),('procedure',WNDPROC),('extraClass',C.c_int),('extraWindow',C.c_int),('instance',W.HINSTANCE),('icon',W.HICON),('cursor',W.HANDLE),('background',W.HBRUSH),('menu',W.LPCWSTR),('name',W.LPCWSTR)]
class NOTIFYICONDATA(C.Structure):
 _fields_=[('cbSize',W.DWORD),('hWnd',W.HWND),('uID',W.UINT),('uFlags',W.UINT),('uCallbackMessage',W.UINT),('hIcon',W.HICON),('szTip',W.WCHAR*128),('dwState',W.DWORD),('dwStateMask',W.DWORD),('szInfo',W.WCHAR*256),('uVersion',W.UINT),('szInfoTitle',W.WCHAR*64),('dwInfoFlags',W.DWORD),('guidItem',GUID),('hBalloonIcon',W.HICON)]
class Tray:
 def __init__(self,hwnd,icon,on_open,on_close,root=None):
  from .tray_menu import TrayPopup
  self.on_open=on_open;self.on_close=on_close;self.root=root;self.pending=queue.SimpleQueue();self.popup=TrayPopup(root,icon,on_open,on_close)
  self.hwnd=None;self.icon=None;self.registered=False;self.added=False
  self.user=C.WinDLL('user32',use_last_error=True);self.shell=C.WinDLL('shell32',use_last_error=True);self.kernel=C.WinDLL('kernel32',use_last_error=True)
  self.user.DefWindowProcW.argtypes=[W.HWND,W.UINT,WPARAM,LPARAM];self.user.DefWindowProcW.restype=LRESULT
  self.user.RegisterClassW.argtypes=[C.POINTER(WNDCLASS)];self.user.RegisterClassW.restype=W.WORD
  self.user.UnregisterClassW.argtypes=[W.LPCWSTR,W.HINSTANCE]
  self.user.CreateWindowExW.argtypes=[W.DWORD,W.LPCWSTR,W.LPCWSTR,W.DWORD,C.c_int,C.c_int,C.c_int,C.c_int,W.HWND,W.HMENU,W.HINSTANCE,C.c_void_p];self.user.CreateWindowExW.restype=W.HWND
  self.user.DestroyWindow.argtypes=[W.HWND]
  self.user.LoadImageW.argtypes=[W.HINSTANCE,W.LPCWSTR,W.UINT,C.c_int,C.c_int,W.UINT];self.user.LoadImageW.restype=W.HANDLE
  self.user.DestroyIcon.argtypes=[W.HICON]
  self.shell.Shell_NotifyIconW.argtypes=[W.DWORD,C.POINTER(NOTIFYICONDATA)];self.shell.Shell_NotifyIconW.restype=W.BOOL
  self.user.RegisterWindowMessageW.argtypes=[W.LPCWSTR];self.restart=self.user.RegisterWindowMessageW('TaskbarCreated')
  self.kernel.GetModuleHandleW.argtypes=[W.LPCWSTR];self.kernel.GetModuleHandleW.restype=W.HINSTANCE;self.instance=self.kernel.GetModuleHandleW(None)
  self.class_name='Muhawwil.Tray.Controller'
  def callback(window,message,wparam,lparam):
   try:
    if message==WM_OPEN:self.pending.put(('open',None));return 0
    if message==WM_TRAY:
     if lparam==0x0203:self.pending.put(('open',None))
     elif lparam in (0x0205,0x007B):self.menu()
     return 0
    if message==self.restart and self.hwnd:self.add();return 0
   except Exception:pass
   return self.user.DefWindowProcW(window,message,wparam,lparam)
  self.callback=WNDPROC(callback)
  try:
   wc=WNDCLASS();wc.procedure=self.callback;wc.instance=self.instance;wc.name=self.class_name
   if not self.user.RegisterClassW(C.byref(wc)):raise C.WinError(C.get_last_error())
   self.registered=True
   # Hidden top-level tool window receives TaskbarCreated broadcasts and single-instance IPC.
   self.hwnd=self.user.CreateWindowExW(0x80,self.class_name,'Muhawwil.Tray',0x80000000,0,0,0,0,None,None,self.instance,None)
   if not self.hwnd:raise C.WinError(C.get_last_error())
   self.icon=self.user.LoadImageW(None,str(icon),1,0,0,0x10|0x40)
   if not self.icon:raise C.WinError(C.get_last_error())
   self.data=NOTIFYICONDATA();self.data.cbSize=C.sizeof(self.data);self.data.hWnd=self.hwnd;self.data.uID=1;self.data.uFlags=7;self.data.uCallbackMessage=WM_TRAY;self.data.hIcon=self.icon;self.data.szTip='مُحوّل'
   if not self.add():raise OSError('تعذّر إضافة أيقونة مُحوّل بجانب الساعة.')
  except Exception:self.close();raise
 def add(self):
  self.added=bool(self.shell.Shell_NotifyIconW(0,C.byref(self.data)));return self.added
 def menu(self):
  point=W.POINT();self.user.GetCursorPos(C.byref(point));self.pending.put(('menu',(point.x,point.y)))
 def poll(self):
  while not self.pending.empty():
   action,value=self.pending.get_nowait()
   if action=='open':self.on_open()
   elif action=='menu':self.popup.show(*value)
 def close(self):
  self.popup.close()
  if self.added:self.shell.Shell_NotifyIconW(2,C.byref(self.data));self.added=False
  if self.hwnd:self.user.DestroyWindow(self.hwnd);self.hwnd=None
  if self.icon:self.user.DestroyIcon(self.icon);self.icon=None
  if self.registered:self.user.UnregisterClassW(self.class_name,self.instance);self.registered=False
