"""Resident tray app: select a file in Explorer, hold Shift, click a format."""
import os,sys,ctypes as C,threading,queue,subprocess,json,time,math
from pathlib import Path
from ctypes import wintypes as W
from .wheel_model import choices
from .wheel_surface import SIZE,CENTER,hit_test,opening_point
from .wheel_gesture import ShiftHold
from .wheel_animation import OPEN_SCALE,OPEN_ROTATION,OPEN_DURATION,HOVER_DURATION,opening_pose,frame_delay
from .wheel_jobs import convert_drop
from .wheel_info import selection_info,folder_selection_info
from . import settings
from .keybind import is_pressed
ROOT=Path(__file__).resolve().parents[1]
MOUSE_BUTTONS=(1,2,4,5,6)

from .shell_selection import selected_paths as explorer_selection,SHELL_CLASSES,ShellSelection

class Wheel:
 def __init__(self):
  import tkinter as tk
  from .wheel_ole import DropTarget
  self.tk=tk;self.root=tk.Tk();self.root.title('Muhawwil.Background');self.root.withdraw();self.root.overrideredirect(True);self.root.attributes('-topmost',True)
  self.root.configure(bg='#010203');self.root.attributes('-transparentcolor','#010203')
  self.canvas=tk.Canvas(self.root,width=SIZE,height=SIZE,bg='#010203',highlightthickness=0);self.canvas.pack()
  self.user=C.WinDLL('user32',use_last_error=True);self.user.GetForegroundWindow.restype=W.HWND
  self.user.GetAncestor.argtypes=[W.HWND,W.UINT];self.user.GetAncestor.restype=W.HWND
  self.user.GetAsyncKeyState.argtypes=[C.c_int];self.user.GetAsyncKeyState.restype=C.c_short
  self.user.SetWindowPos.argtypes=[W.HWND,W.HWND,C.c_int,C.c_int,C.c_int,C.c_int,W.UINT]
  self.user.GetClassNameW.argtypes=[W.HWND,W.LPWSTR,C.c_int]
  self.root.update_idletasks();self.hwnd=self.user.GetAncestor(self.root.winfo_id(),2)
  from .wheel_compositor import WheelCompositor
  self.compositor=WheelCompositor(self.root)
  self.target=DropTarget(self.hwnd,self.hover,self.drop,lambda:None)
  self.events=queue.Queue();self.items=[];self.active=False;self.origin=None;self.seeking=False;self.triggered=False;self.highlight=None;self.busy=False;self.started=time.monotonic();self.animation_id=0;self.weights=[]
  self.dismiss_buttons=None;self.paths=[];self.gesture=ShiftHold();self.ui_process=None;self.closing=False;self.mode='select'
  self.shortcut=settings.load()['wheelShortcut'];self.shortcut_checked=0
  self.selection_id=0;self.ready_selection=None;self.opening_id=0;self.open_scale=1;self.open_rotation=0
  self.selection=None
  try:self.selection=ShellSelection()
  except OSError:pass
  self.root.report_callback_exception=self.callback_error
  self.canvas.bind('<ButtonRelease-1>',self.click_choice)
  self.canvas.bind('<Motion>',lambda event:self.hover(event.x_root,event.y_root))
  self.root.bind('<Escape>',lambda event:self.hide())
  self.root.bind('<Left>',lambda event:self.select_next(-1))
  self.root.bind('<Right>',lambda event:self.select_next(1))
  self.root.bind('<Return>',lambda event:self.confirm_choice())
  from .wheel_tray import Tray
  self.tray=Tray(self.hwnd,ROOT/'public'/'Muhawwil.ico',self.open_ui,self.request_close,root=self.root)
  ROOT.joinpath('.runtime','wheel-error.txt').unlink(missing_ok=True)
  self.write_status()
  self.motion=None
  try:
   from .gsap_motion import GsapMotion
   self.motion=GsapMotion()
  except OSError:pass
  self.root.after(16,self.motion_tick)
  self.root.after(16,self.tick)
  if '--open-ui' in sys.argv:self.root.after(100,self.open_ui)
 def callback_error(self,kind,value,tb):
  import traceback
  ROOT.joinpath('.runtime','wheel-error.txt').write_text(''.join(traceback.format_exception(kind,value,tb)),encoding='utf-8')
 def write_status(self):
  ROOT.joinpath('.runtime','wheel-status.json').write_text(json.dumps({'ready':True,'pid':os.getpid(),'oleDropTarget':True,'tray':True,'gesture':'shortcut-hold','shortcut':self.shortcut,'holdMs':round(self.gesture.delay*1000),'openingMs':round(OPEN_DURATION*1000),'selectionMode':'resident' if self.selection else 'one-shot'}),encoding='utf-8')
 def refresh_shortcut(self,now):
  if now-self.shortcut_checked<.5:return
  self.shortcut_checked=now;preferences=settings.load();shortcut=preferences['wheelShortcut']
  popup=getattr(self,'notice_popup',None)
  if popup:
   popup.set_theme(preferences.get('theme'));popup.set_language(preferences.get('language','ar'))
  theme=settings.appearance(preferences.get('theme'))
  tray=getattr(self,'tray',None)
  if tray:
   tray.popup.set_theme(theme);tray.popup.set_language(preferences.get('language','ar'))
  if theme!=getattr(self,'wheel_theme',None):
   self.wheel_theme=theme
   if getattr(self,'active',False):self.draw()
  if shortcut!=self.shortcut:
   self.shortcut=shortcut;self.gesture=ShiftHold();self.write_status()
 def request_close(self):
  if not self.closing:self.closing=True;self.root.after_idle(self.root.quit)
 def open_ui(self):
  if self.ui_process and self.ui_process.poll() is None:
   if not getattr(self,'restoring_ui',False):
    self.restoring_ui=True;threading.Thread(target=self.restore_ui,args=(self.ui_process.pid,),daemon=True).start()
   return
  try:
   self.ui_process=subprocess.Popen([sys.executable,str(ROOT/'desktop.py'),'--ui-only'],cwd=ROOT,creationflags=subprocess.CREATE_NO_WINDOW)
  except OSError:
   self.events.put(('notice','تعذّر فتح مُحوّل. حاول مرة ثانية.'))
 def restore_ui(self,pid):
  from .desktop_restore import request_restore
  try:
   if not request_restore(pid):self.events.put(('notice','تعذّر إظهار الواجهة. حاول مرة ثانية.'))
  finally:self.restoring_ui=False
 def click_choice(self,event):
  if self.active and self.mode=='select':
   index=self.choice_at(event.x,event.y)
   if index is not None:self.drop(self.paths,index)
   else:self.hide()
 def select_next(self,step):
  if self.active and self.items:self.highlight=((self.highlight or 0)+step)%len(self.items);self.transition()
 def confirm_choice(self):
  if self.active and self.highlight is not None and self.mode=='select':self.drop(self.paths,self.highlight)
 def down(self,key):return bool(self.user.GetAsyncKeyState(key)&0x8000)
 def position(self):
  point=W.POINT();self.user.GetCursorPos(C.byref(point));return point.x,point.y
 def find_selection(self,hwnd,desktop=False,request_id=0):
  try:
   reader=self.selection.selected_paths if self.selection and not self.selection.failed else explorer_selection
   paths=reader(hwnd,desktop)
  except Exception:paths=[]
  self.events.put(('paths',(paths,hwnd,request_id)))
 def choice_at(self,x,y):
  point=opening_point(x,y,getattr(self,'open_scale',1),getattr(self,'open_rotation',0))
  return hit_test(*point,len(self.items))
 def display(self,paths):
  if getattr(self,'info_cancel',None):self.info_cancel.set()
  self.info_cancel=threading.Event();self.info_id=getattr(self,'info_id',0)+1
  self.items=choices(paths);self.paths=list(paths);self.selection_info=selection_info(paths)
  folder_info=self.selection_info[1]=='…'
  if not self.items and not folder_info:self.notice('لا توجد صيغ تحويل متاحة لهذه الملفات.');return
  self.mode='drag' if self.down(1) else 'select'
  self.dismiss_buttons=tuple(self.down(key) for key in MOUSE_BUTTONS)
  self.wheel_theme=settings.appearance(settings.load().get('theme'))
  x,y=self.position();self.x=x-int(CENTER);self.y=y-int(CENTER)
  # Clamp to the monitor work area, including monitors with negative origins.
  class RECT(C.Structure):_fields_=[('left',W.LONG),('top',W.LONG),('right',W.LONG),('bottom',W.LONG)]
  class INFO(C.Structure):_fields_=[('size',W.DWORD),('monitor',RECT),('work',RECT),('flags',W.DWORD)]
  self.user.MonitorFromPoint.argtypes=[W.POINT,W.DWORD];self.user.MonitorFromPoint.restype=W.HMONITOR
  self.user.GetMonitorInfoW.argtypes=[W.HMONITOR,C.POINTER(INFO)]
  info=INFO();info.size=C.sizeof(info)
  if self.user.GetMonitorInfoW(self.user.MonitorFromPoint(W.POINT(x,y),2),C.byref(info)):
   self.x=max(info.work.left,min(self.x,info.work.right-SIZE));self.y=max(info.work.top,min(self.y,info.work.bottom-SIZE))
  self.root.geometry(f'{SIZE}x{SIZE}{self.x:+d}{self.y:+d}');self.active=True;self.highlight=None;self.weights=[0.0]*len(self.items);self.animation_id+=1
  reduced=self.reduced_motion()
  self.open_scale,self.open_rotation=(1,0) if reduced else self.wheel_opening_pose(0)
  self.draw()
  self.root.deiconify();self.root.update_idletasks()
  if self.mode=='select':self.canvas.focus_set()
  # Show without activation so Explorer retains the OLE drag loop.
  self.user.SetWindowPos(self.hwnd,-1,self.x,self.y,SIZE,SIZE,0x10|0x40)
  self.start_opening(reduced)
  if folder_info:threading.Thread(target=self.find_folder_info,args=(self.paths,self.info_id,self.info_cancel),daemon=True).start()
 def find_folder_info(self,paths,identifier,cancel):
  info=folder_selection_info(paths,cancel.is_set)
  if info is not None and not cancel.is_set():self.events.put(('info',(identifier,info)))
 def apply_info(self,identifier,info):
  if self.active and identifier==getattr(self,'info_id',None):self.selection_info=info;self.draw()
 def wheel_opening_pose(self,progress):
  if self.wheel_theme!='dark':return opening_pose(progress)
  eased=1-(1-progress)**3
  return .86+.14*eased,-3*(1-eased)
 def start_opening(self,reduced):
  motion=getattr(self,'motion',None)
  if self.wheel_theme!='dark' and motion and not motion.failed:
   try:motion.send(len(self.items),reset=True,reduced=reduced,opening=True);return
   except (OSError,ValueError):motion.close();self.motion=None
  if reduced:self.open_scale=1;self.open_rotation=0;self.draw();return
  token=self.opening_id=getattr(self,'opening_id',0)+1;start=time.monotonic()
  def frame():
   if token!=self.opening_id or not self.active:return
   frame_started=time.perf_counter();progress=min(1,(time.monotonic()-start)/(.28 if self.wheel_theme=='dark' else OPEN_DURATION))
   self.open_scale,self.open_rotation=self.wheel_opening_pose(progress);self.draw()
   if progress<1:self.root.after(frame_delay(frame_started,time.perf_counter()),frame)
  frame()
 def draw(self):
  from PIL import ImageTk
  from .wheel_surface import render,native_surface,opening_surface
  theme=getattr(self,'wheel_theme','light')
  compositor=getattr(self,'compositor',None)
  live=compositor and compositor.configure(theme=='dark')
  painted=opening_surface(render(tuple(item['label'] for item in self.items),self.weights,theme,self.highlight,getattr(self,'selection_info',None)),getattr(self,'open_scale',1),getattr(self,'open_rotation',0))
  if live and compositor.paint(painted):return
  if live:compositor.configure(False)
  image=native_surface(painted)
  if getattr(self,'surface_photo',None) is None:
   self.surface_photo=ImageTk.PhotoImage(image,master=self.root);self.canvas.delete('all');self.canvas.create_image(CENTER,CENTER,image=self.surface_photo)
  else:self.surface_photo.paste(image)
 def reduced_motion(self):
  value=W.BOOL(True)
  self.user.SystemParametersInfoW(0x1042,0,C.byref(value),0)
  return not value.value
 def motion_tick(self):
  if self.closing:return
  frame_started=time.perf_counter()
  try:self.render_motion_frame()
  finally:
   if not self.closing:self.root.after(frame_delay(frame_started,time.perf_counter()),self.motion_tick)
 def render_motion_frame(self):
  if getattr(self,'notice_popup',None):self.notice_popup.poll()
  if self.motion and not self.motion.failed:
   frame=self.motion.latest_frame()
   if self.active and getattr(self,'wheel_theme','light')!='dark' and frame is not None and len(frame['weights'])==len(self.items):
    self.weights=frame['weights'];pose=frame['opening'];self.open_scale=pose['scale'];self.open_rotation=pose['rotation'];self.draw()
  elif self.motion and self.motion.failed and self.active and getattr(self,'wheel_theme','light')!='dark' and (self.open_scale!=1 or self.open_rotation!=0):
   self.open_scale=1;self.open_rotation=0;self.draw()
 def transition(self):
  motion=getattr(self,'motion',None)
  if getattr(self,'wheel_theme','light')!='dark' and motion and not motion.failed:
   try:motion.send(len(self.items),self.highlight,reduced=self.reduced_motion());return
   except (OSError,ValueError):motion.close();self.motion=None
  token=self.animation_id=self.animation_id+1;start=time.monotonic();initial=list(self.weights);target=[1.0 if i==self.highlight else 0.0 for i in range(len(self.items))]
  if self.reduced_motion():self.weights=target;self.draw();return
  def frame():
   if token!=self.animation_id or not self.active:return
   frame_started=time.perf_counter()
   from .wheel_animation import ease
   progress=min(1,(time.monotonic()-start)/HOVER_DURATION);value=ease(progress);self.weights=[a+(b-a)*value for a,b in zip(initial,target)];self.draw()
   if progress<1:self.root.after(frame_delay(frame_started,time.perf_counter()),frame)
  frame()
 def hover(self,x,y):
  selected=self.choice_at(x-self.x,y-self.y) if self.active else None
  if selected!=self.highlight:self.highlight=selected;self.transition()
  return selected
 def dismiss_outside_click(self,position):
  # Reuse the existing 16ms gesture tick: no hook, extra timer or swallowed click.
  if not self.active or self.mode!='select':return
  current=tuple(self.down(key) for key in MOUSE_BUTTONS)
  previous=getattr(self,'dismiss_buttons',None) or current
  self.dismiss_buttons=current
  if not any(down and not before for down,before in zip(current,previous)):return
  x,y=opening_point(position[0]-self.x,position[1]-self.y,getattr(self,'open_scale',1),getattr(self,'open_rotation',0))
  radius=CENTER-8 if self.items else 44
  if (x-CENTER)**2+(y-CENTER)**2>radius**2:self.hide()
 def hide(self):
  if getattr(self,'info_cancel',None):self.info_cancel.set()
  self.active=False;self.dismiss_buttons=None;self.animation_id+=1;self.opening_id+=1
  if self.motion and not self.motion.failed:
   try:self.motion.stop()
   except (OSError,ValueError):self.motion.close();self.motion=None
  self.user.SetWindowPos(self.hwnd,0,0,0,0,0,0x80|0x13);self.root.withdraw()
 def drop(self,paths,index):
  if self.busy or index>=len(self.items):return False
  choice=self.items[index]
  if not any(item['tool']==choice['tool'] and item['format']==choice['format'] for item in choices(paths)):return False
  self.hide();self.busy=True;threading.Thread(target=self.convert,args=(paths,choice),daemon=True).start();return True
 def convert(self,paths,choice):
  try:
   convert_drop(paths,choice,lambda text:self.events.put(('notice',text)))
  except Exception as exc:self.events.put(('notice',str(exc)))
  finally:self.events.put(('done',None))
 def notice(self,text):
  if not getattr(self,'notice_popup',None):
   from .notice_popup import NoticePopup
   self.notice_popup=NoticePopup(self.root,ROOT/'public'/'Muhawwil.ico',lambda:getattr(self,'motion',None),self.reduced_motion)
  self.notice_popup.show(text)
 def tick(self):
  if self.closing:return
  try:self.poll_inputs()
  finally:
   if not self.closing:self.root.after(16,self.tick)
 def poll_inputs(self):
  self.tray.poll()
  now=time.monotonic();self.refresh_shortcut(now)
  pressed=is_pressed(self.shortcut,self.down);position=self.position();hwnd=self.user.GetForegroundWindow();name=C.create_unicode_buffer(128);self.user.GetClassNameW(hwnd,name,128)
  eligible=name.value in SHELL_CLASSES and not self.active and not self.busy
  if not pressed or not eligible:
   if self.seeking or self.ready_selection is not None:self.selection_id+=1;self.seeking=False;self.ready_selection=None
  elif self.gesture.since is None and not self.gesture.fired:
   self.selection_id+=1;self.seeking=True
   threading.Thread(target=self.find_selection,args=(hwnd,name.value in ['Progman','WorkerW'],self.selection_id),daemon=True).start()
  self.gesture.update(pressed,eligible,now)
  try:
   while True:
    kind,data=self.events.get_nowait()
    if kind=='paths':
     paths,source,request_id=data
     if request_id==self.selection_id:self.seeking=False;self.ready_selection=(paths,source)
    elif kind=='notice':self.notice(data)
    elif kind=='info':self.apply_info(*data)
    elif kind=='done':self.busy=False
  except queue.Empty:pass
  if self.ready_selection is not None and self.gesture.fired and pressed and eligible:
   paths,source=self.ready_selection;self.ready_selection=None
   if hwnd==source:
    if paths:self.display(paths)
    else:self.notice(f'حدّد ملف أو مجلد، ثم اضغط مطولًا على {self.shortcut} لإظهار القائمة.')
  if self.active:
   self.dismiss_outside_click(position)
   if self.mode=='drag' and not self.down(1):self.hide()
   elif self.mode=='drag':self.hover(*position)
   if self.down(0x1b):self.hide()
  if getattr(self,'notice_popup',None) and self.notice_popup.active and self.down(0x1b):self.notice_popup.dismiss()
 def run(self):
  try:self.root.mainloop()
  finally:
   if getattr(self,'info_cancel',None):self.info_cancel.set()
   if getattr(self,'notice_popup',None):self.notice_popup.close()
   self.tray.close();self.target.close()
   if self.selection:self.selection.close()
   if self.motion:self.motion.close()
   if self.ui_process:
    from .server import stop_process
    stop_process(self.ui_process)
   from .server import shutdown_jobs
   shutdown_jobs()
   ROOT.joinpath('.runtime','wheel-status.json').unlink(missing_ok=True)

def main():
 if os.name!='nt':raise SystemExit('Desktop wheel requires Windows.')
 ROOT.joinpath('.runtime').mkdir(exist_ok=True)
 kernel=C.WinDLL('kernel32',use_last_error=True)
 kernel.CreateMutexW.argtypes=[C.c_void_p,W.BOOL,W.LPCWSTR];kernel.CreateMutexW.restype=W.HANDLE
 kernel.CloseHandle.argtypes=[W.HANDLE]
 mutex=kernel.CreateMutexW(None,False,'Local\\Muhawwil.DesktopWheel.BackgroundV2')
 if C.get_last_error()==183:
  if '--open-ui' in sys.argv:
   user=C.WinDLL('user32');user.FindWindowW.argtypes=[W.LPCWSTR,W.LPCWSTR];user.FindWindowW.restype=W.HWND
   user.PostMessageW.argtypes=[W.HWND,W.UINT,C.c_size_t,C.c_ssize_t]
   hwnd=user.FindWindowW(None,'Muhawwil.Tray')
   if hwnd:user.PostMessageW(hwnd,0x8002,0,0)
  kernel.CloseHandle(mutex);return
 try:Wheel().run()
 except Exception as exc:
  ROOT.joinpath('.runtime','wheel-error.txt').write_text(type(exc).__name__+': '+str(exc),encoding='utf-8');raise
 finally:kernel.CloseHandle(mutex)
if __name__=='__main__':main()
