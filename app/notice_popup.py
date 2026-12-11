"""Branded native notifications: paint once, animate opacity/position only."""
import ctypes as C
from ctypes import wintypes as W
import json,math,time
from pathlib import Path
from PIL import Image,ImageDraw
from .tray_menu import arabic_label,menu_lockup
from .wheel_surface import native_surface,TRANSPARENT_KEY
from .wheel_animation import frame_delay
from . import settings
from .i18n import translate

WIDTH=356;RATIO=2
PALETTES={
 'dark':{'body':'#0B0B0D','line':'#2C2C32','ink':'#ECECF1'},
 'light':{'body':'#FFFFFF','line':'#E5E5EA','ink':'#29292F'}}
BACKGROUND=PALETTES['dark']['body']
MOTION=json.loads(Path(__file__).with_name('notice_motion.json').read_text(encoding='utf-8'))

def render_notice(icon_path,message,theme='dark',locale='ar'):
 theme=theme if theme in PALETTES else 'light';palette=PALETTES[theme]
 body=arabic_label(str(translate(message,locale)).strip()[:600],palette['ink'],palette['body'],width=WIDTH-40,height=72 if locale=="en" else 54,size=13,wrap=True,locale=locale)
 height=max(100,64+math.ceil(body.height/RATIO)+18)
 image=Image.new('RGBA',(WIDTH*RATIO,height*RATIO));draw=ImageDraw.Draw(image)
 draw.rounded_rectangle((0,0,WIDTH*RATIO-1,height*RATIO-1),radius=11*RATIO,fill=palette['body'],outline=palette['line'],width=RATIO)
 lockup=menu_lockup(str(icon_path),theme)
 image.alpha_composite(lockup,((WIDTH-20)*RATIO-lockup.width,13*RATIO))
 draw.line((20*RATIO,52*RATIO,(WIDTH-20)*RATIO,52*RATIO),fill=palette['line'],width=RATIO)
 image.paste(body,(20*RATIO,64*RATIO))
 return image.resize((WIDTH,height),Image.Resampling.LANCZOS)

def notice_position(width,height,work):
 left,top,right,bottom=work
 return max(left,right-width-20),max(top,min(top+20,bottom-height-8))

def monitor_work_area():
 user=C.WinDLL('user32',use_last_error=True)
 class INFO(C.Structure):_fields_=[('size',W.DWORD),('monitor',W.RECT),('work',W.RECT),('flags',W.DWORD)]
 user.MonitorFromPoint.argtypes=[W.POINT,W.DWORD];user.MonitorFromPoint.restype=W.HMONITOR
 user.GetMonitorInfoW.argtypes=[W.HMONITOR,C.POINTER(INFO)]
 point=W.POINT();user.GetCursorPos(C.byref(point));info=INFO();info.size=C.sizeof(info)
 if user.GetMonitorInfoW(user.MonitorFromPoint(point,2),C.byref(info)):return (info.work.left,info.work.top,info.work.right,info.work.bottom)
 return (0,0,user.GetSystemMetrics(0),user.GetSystemMetrics(1))

class NoticePopup:
 def __init__(self,root,icon,motion,reduced_motion):
  self.root=root;self.icon=icon;self.motion=motion;self.reduced_motion=reduced_motion;self.theme='dark';self.message=''
  self.window=None;self.active=False;self.hiding=False;self.using_gsap=False;self.expiry=None;self.token=0;self.opacity=0;self.offset=MOTION['enterOffset'];self.generation=0
 def create_window(self):
  import tkinter as tk
  self.window=tk.Toplevel(self.root);self.window.withdraw();self.window.overrideredirect(True)
  self.window.attributes('-topmost',True);self.window.attributes('-toolwindow',True);self.window.attributes('-transparentcolor',TRANSPARENT_KEY);self.window.attributes('-alpha',0)
  self.window.configure(bg=TRANSPARENT_KEY);self.window.protocol('WM_DELETE_WINDOW',self.dismiss)
  self.canvas=tk.Canvas(self.window,bg=TRANSPARENT_KEY,highlightthickness=0);self.canvas.pack()
  self.canvas.bind('<ButtonRelease-1>',lambda event:self.dismiss());self.window.bind('<Escape>',lambda event:self.dismiss())
  self.window.update_idletasks()
  # Never take focus from Explorer or interrupt a file selection/drag.
  user=C.WinDLL('user32',use_last_error=True);user.GetAncestor.argtypes=[W.HWND,W.UINT];user.GetAncestor.restype=W.HWND
  self.hwnd=user.GetAncestor(self.window.winfo_id(),2)
  get_style=user.GetWindowLongPtrW if C.sizeof(C.c_void_p)==8 else user.GetWindowLongW
  set_style=user.SetWindowLongPtrW if C.sizeof(C.c_void_p)==8 else user.SetWindowLongW
  get_style.argtypes=[W.HWND,C.c_int];get_style.restype=C.c_ssize_t
  set_style.argtypes=[W.HWND,C.c_int,C.c_ssize_t];set_style.restype=C.c_ssize_t
  set_style(self.hwnd,-20,get_style(self.hwnd,-20)|0x08000000)
 def show(self,message):
  if self.window is None:self.create_window()
  self.cancel_expiry();reset=not self.active;self.token+=1;self.active=True;self.hiding=False
  self.message=str(message);prefs=settings.load();self.theme=settings.appearance(prefs.get('theme'));self.locale=prefs.get('language','ar')
  self.window.title(translate('مُحوّل —',self.locale)+' '+translate(self.message,self.locale))
  self.paint()
  self.x,self.y=notice_position(self.width,self.height,monitor_work_area())
  if reset:
   reduced=self.reduced_motion();self.opacity=1 if reduced else 0;self.offset=0 if reduced else MOTION['enterOffset']
  self.apply_pose(self.opacity,self.offset);self.window.deiconify()
  user=C.WinDLL('user32');user.SetWindowPos.argtypes=[W.HWND,W.HWND,C.c_int,C.c_int,C.c_int,C.c_int,W.UINT]
  user.SetWindowPos(self.hwnd,-1,self.x,self.y+round(self.offset),self.width,self.height,0x10|0x40)
  self.apply_pose(self.opacity,self.offset)
  self.animate(True,reset)
  self.expiry=self.root.after(MOTION['visibleMs'],self.dismiss)
 def paint(self):
  from PIL import ImageTk
  locale=getattr(self,'locale','ar')
  painted=render_notice(self.icon,self.message,self.theme,locale) if locale=='en' else render_notice(self.icon,self.message,self.theme)
  image=native_surface(painted);self.width,self.height=image.size
  self.canvas.configure(width=self.width,height=self.height);self.photo=ImageTk.PhotoImage(image,master=self.window)
  self.canvas.delete('all');self.canvas.create_image(0,0,anchor='nw',image=self.photo)
 def set_language(self,locale):
  if not self.active or self.hiding or locale==getattr(self,'locale','ar'):return
  self.locale=locale
  self.window.title(translate('مُحوّل —',locale)+' '+translate(self.message,locale))
  self.paint()
  self.x,self.y=notice_position(self.width,self.height,monitor_work_area())
  self.window.geometry(f'{self.width}x{self.height}')
  self.apply_pose(self.opacity,self.offset)
 def set_theme(self,theme):
  theme=settings.appearance(theme)
  if not self.active or self.hiding or theme==self.theme:return False
  self.theme=theme;self.paint();self.apply_pose(self.opacity,self.offset)
  return True
 def cancel_expiry(self):
  if self.expiry is not None:self.root.after_cancel(self.expiry);self.expiry=None
 def dismiss(self):
  if not self.active or self.hiding:return
  self.cancel_expiry();self.hiding=True;self.token+=1;self.animate(False)
 def animate(self,visible,reset=False):
  reduced=self.reduced_motion();motion=self.motion()
  if motion and not motion.failed:
   try:
    self.generation=motion.send_notice(visible,reset,reduced);self.using_gsap=True
    self.last_motion_frame=time.monotonic();return
   except (OSError,ValueError):pass
  self.fallback(visible,reduced)
 def fallback(self,visible,reduced):
  self.using_gsap=False;token=self.token;start=time.monotonic();initial=(self.opacity,self.offset)
  target=(1 if visible else 0,0 if reduced or visible else MOTION['exitOffset'])
  duration=0 if reduced else MOTION['enterDuration'] if visible else MOTION['exitDuration']
  def frame():
   if token!=self.token or not self.active:return
   began=time.perf_counter();t=min(1,(time.monotonic()-start)/duration) if duration else 1
   eased=1-(1-t)**4 if visible else 4*t**3 if t<.5 else 1-(-2*t+2)**3/2
   self.apply_pose(*(a+(b-a)*eased for a,b in zip(initial,target)))
   if t<1:self.root.after(frame_delay(began,time.perf_counter()),frame)
   elif not visible:self.finish_hide()
  frame()
 def apply_pose(self,opacity,offset):
  self.opacity=max(0,min(1,opacity));self.offset=offset
  self.window.attributes('-alpha',self.opacity)
  if not self.window.winfo_ismapped():self.window.geometry(f'{self.width}x{self.height}')
  user=C.WinDLL('user32');user.SetWindowPos.argtypes=[W.HWND,W.HWND,C.c_int,C.c_int,C.c_int,C.c_int,W.UINT]
  user.SetWindowPos(self.hwnd,None,self.x,self.y+round(offset),0,0,0x15)
 def poll(self):
  if not self.active or not self.using_gsap:return
  motion=self.motion()
  if not motion or motion.failed:self.fallback(not self.hiding,self.reduced_motion());return
  frame=motion.latest_notice_frame()
  if frame is None or frame['generation']!=self.generation:
   if time.monotonic()-getattr(self,'last_motion_frame',time.monotonic())>.24:self.fallback(not self.hiding,self.reduced_motion())
   return
  self.last_motion_frame=time.monotonic()
  self.apply_pose(frame['opacity'],frame['offset'])
  if frame['done'] and self.hiding:self.finish_hide()
 def finish_hide(self):
  self.active=False;self.hiding=False;self.using_gsap=False;self.window.withdraw()
 def close(self):
  self.cancel_expiry();self.token+=1;self.active=False;self.using_gsap=False
  if self.window is not None:self.window.destroy();self.window=None
