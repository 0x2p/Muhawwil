"""Minimal Windows OLE IDropTarget. COPY-only; never synthesize mouse/keyboard input."""
import ctypes as C
from ctypes import wintypes as W
HRESULT=C.c_long;ULONG=W.ULONG;DWORD=W.DWORD;LPVOID=C.c_void_p
class GUID(C.Structure):_fields_=[('a',DWORD),('b',W.WORD),('c',W.WORD),('d',C.c_ubyte*8)]
class POINTL(C.Structure):_fields_=[('x',W.LONG),('y',W.LONG)]
class FORMATETC(C.Structure):_fields_=[('format',W.WORD),('target',LPVOID),('aspect',DWORD),('index',W.LONG),('tymed',DWORD)]
class STGMEDIUM(C.Structure):_fields_=[('tymed',DWORD),('handle',LPVOID),('release',LPVOID)]
CALL=C.WINFUNCTYPE
QI=CALL(HRESULT,LPVOID,C.POINTER(GUID),C.POINTER(LPVOID));REF=CALL(ULONG,LPVOID)
ENTER=CALL(HRESULT,LPVOID,LPVOID,DWORD,POINTL,C.POINTER(DWORD));OVER=CALL(HRESULT,LPVOID,DWORD,POINTL,C.POINTER(DWORD));LEAVE=CALL(HRESULT,LPVOID)
class VT(C.Structure):_fields_=[('query',QI),('addref',REF),('release',REF),('enter',ENTER),('over',OVER),('leave',LEAVE),('drop',ENTER)]
class OBJECT(C.Structure):_fields_=[('vt',C.POINTER(VT))]
ole=C.OleDLL('ole32');shell=C.WinDLL('shell32');user=C.WinDLL('user32')
ole.RegisterDragDrop.argtypes=[W.HWND,LPVOID];ole.RegisterDragDrop.restype=HRESULT
ole.RevokeDragDrop.argtypes=[W.HWND];ole.ReleaseStgMedium.argtypes=[C.POINTER(STGMEDIUM)]
shell.DragQueryFileW.argtypes=[LPVOID,W.UINT,W.LPWSTR,W.UINT];shell.DragQueryFileW.restype=W.UINT

def dropped_paths(data):
 table=C.cast(data,C.POINTER(C.POINTER(LPVOID))).contents
 get=CALL(HRESULT,LPVOID,C.POINTER(FORMATETC),C.POINTER(STGMEDIUM))(table[3])
 fmt=FORMATETC(15,None,1,-1,1);medium=STGMEDIUM()
 if get(data,C.byref(fmt),C.byref(medium))<0:return []
 try:
  count=shell.DragQueryFileW(medium.handle,0xFFFFFFFF,None,0)
  if not 1<=count<=30:return []
  paths=[]
  for index in range(count):
   length=shell.DragQueryFileW(medium.handle,index,None,0);buf=C.create_unicode_buffer(length+1);shell.DragQueryFileW(medium.handle,index,buf,length+1);paths.append(buf.value)
  return paths
 finally:ole.ReleaseStgMedium(C.byref(medium))

class DropTarget:
 def __init__(self,hwnd,hover,drop,leave):
  self.hwnd=hwnd;self.count=1;self.hover=hover;self.drop=drop;self.leave=leave;self.accepted=False
  def query(this,guid,out):
   # IID_IUnknown and IID_IDropTarget only.
   raw=C.string_at(guid,16)
   if raw not in [bytes.fromhex('0000000000000000c000000000000046'),bytes.fromhex('2201000000000000c000000000000046')]:out[0]=None;return -2147467262
   out[0]=C.addressof(self.obj);self.count+=1;return 0
  def addref(this):self.count+=1;return self.count
  def release(this):self.count=max(0,self.count-1);return self.count
  def enter(this,data,keys,point,effect):
   try:self.accepted=bool(dropped_paths(data));effect[0]=1 if self.accepted and self.hover(point.x,point.y) is not None else 0
   except Exception:self.accepted=False;effect[0]=0
   return 0
  def over(this,keys,point,effect):
   try:effect[0]=1 if self.accepted and self.hover(point.x,point.y) is not None else 0
   except Exception:effect[0]=0
   return 0
  def leave_(this):self.accepted=False;self.leave();return 0
  def drop_(this,data,keys,point,effect):
   try:
    index=self.hover(point.x,point.y);paths=dropped_paths(data)
    effect[0]=1 if index is not None and paths and self.drop(paths,index) else 0
   except Exception:effect[0]=0
   return 0
  self.callbacks=[QI(query),REF(addref),REF(release),ENTER(enter),OVER(over),LEAVE(leave_),ENTER(drop_)]
  self.vt=VT(*self.callbacks);self.obj=OBJECT(C.pointer(self.vt))
  ole.OleInitialize(None)
  result=ole.RegisterDragDrop(hwnd,C.byref(self.obj))
  if result<0:raise OSError('RegisterDragDrop failed: '+hex(result&0xffffffff))
 def close(self):ole.RevokeDragDrop(self.hwnd);ole.OleUninitialize()
