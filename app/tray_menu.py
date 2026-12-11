"""Small branded tray-menu renderer and native keyboard-accessible popup."""
import ctypes as C
from ctypes import wintypes as W
from functools import lru_cache
from pathlib import Path
from PIL import Image,ImageDraw
from .wheel_surface import native_surface,TRANSPARENT_KEY
from .i18n import translate
WIDTH=192;HEIGHT=140;RATIO=2
ROWS=((58,94),(96,132))
PALETTES={
 'light':{'body':'#FFFFFF','line':'#E5E5EA','ink':'#29292F','muted':'#70707A','hover':'#F0F0F4'},
 'dark':{'body':'#202024','line':'#3B3B43','ink':'#F4F4F7','muted':'#B4B4BF','hover':'#34343B'}}

def row_at(x,y):
 if not 6<=x<WIDTH-6:return None
 return next((i for i,(top,bottom) in enumerate(ROWS) if top<=y<bottom),None)

def popup_position(x,y,work):
 left,top,right,bottom=work
 return max(left,min(x-WIDTH+12,right-WIDTH)),max(top,min(y-HEIGHT-8,bottom-HEIGHT))

@lru_cache(maxsize=16)
def arabic_label(value,foreground,background,width=118,height=36,size=13,wrap=False,locale="ar"):
 """GDI shapes Arabic on Windows; Pillow's bundled RAQM is optional."""
 width=round(width*RATIO);height=round(height*RATIO)
 class HEADER(C.Structure):
  _fields_=[('size',W.DWORD),('width',W.LONG),('height',W.LONG),('planes',W.WORD),('bits',W.WORD),('compression',W.DWORD),('imageSize',W.DWORD),('xppm',W.LONG),('yppm',W.LONG),('used',W.DWORD),('important',W.DWORD)]
 class INFO(C.Structure):_fields_=[('header',HEADER),('colors',W.DWORD*1)]
 gdi=C.WinDLL('gdi32',use_last_error=True);user=C.WinDLL('user32',use_last_error=True)
 gdi.CreateCompatibleDC.argtypes=[W.HDC];gdi.CreateCompatibleDC.restype=W.HDC
 gdi.CreateDIBSection.argtypes=[W.HDC,C.POINTER(INFO),W.UINT,C.POINTER(C.c_void_p),W.HANDLE,W.DWORD];gdi.CreateDIBSection.restype=W.HBITMAP
 gdi.CreateFontW.argtypes=[C.c_int]*5+[W.DWORD]*8+[W.LPCWSTR];gdi.CreateFontW.restype=W.HANDLE
 gdi.SelectObject.argtypes=[W.HDC,W.HANDLE];gdi.SelectObject.restype=W.HANDLE
 gdi.DeleteObject.argtypes=[W.HANDLE];gdi.DeleteDC.argtypes=[W.HDC]
 gdi.SetBkMode.argtypes=[W.HDC,C.c_int];gdi.SetTextColor.argtypes=[W.HDC,W.DWORD]
 user.DrawTextW.argtypes=[W.HDC,W.LPCWSTR,C.c_int,C.POINTER(W.RECT),W.UINT]
 info=INFO();info.header=HEADER(C.sizeof(HEADER),width,-height,1,32,0,width*height*4,0,0,0,0)
 dc=gdi.CreateCompatibleDC(None);bits=C.c_void_p();bitmap=None;font=None;old_bitmap=None;old_font=None
 try:
  bitmap=gdi.CreateDIBSection(dc,C.byref(info),0,C.byref(bits),None,0)
  if not bitmap or not bits.value:raise C.WinError(C.get_last_error())
  old_bitmap=gdi.SelectObject(dc,bitmap)
  source=Image.new('RGB',(width,height),background).tobytes('raw','BGRX');C.memmove(bits,source,len(source))
  font=gdi.CreateFontW(-round(size*RATIO),0,0,0,400,0,0,0,1,0,0,4,0,'Segoe UI')
  if not font:raise C.WinError(C.get_last_error())
  old_font=gdi.SelectObject(dc,font);gdi.SetBkMode(dc,1)
  red,green,blue=bytes.fromhex(foreground.lstrip('#'));gdi.SetTextColor(dc,red|(green<<8)|(blue<<16))
  rect=W.RECT(0,0,width,height);flags=0x800|(0x20000|0x2 if locale=="ar" else 0)
  if wrap:
   flags|=0x10|0x8000
   measure=W.RECT(0,0,width,height);user.DrawTextW(dc,value,-1,C.byref(measure),flags|0x400)
   cropped_height=min(height,max(round(18*RATIO),measure.bottom))
  else:flags|=0x20|0x4;cropped_height=height
  user.DrawTextW(dc,value,-1,C.byref(rect),flags)
  gdi.GdiFlush()
  return Image.frombytes('RGB',(width,height),C.string_at(bits,width*height*4),'raw','BGRX').crop((0,0,width,cropped_height))
 finally:
  if old_font:gdi.SelectObject(dc,old_font)
  if old_bitmap:gdi.SelectObject(dc,old_bitmap)
  if font:gdi.DeleteObject(font)
  if bitmap:gdi.DeleteObject(bitmap)
  if dc:gdi.DeleteDC(dc)

@lru_cache(maxsize=4)
def menu_lockup(icon_path,theme):
 theme='dark' if theme=='dark' else 'light'
 path=Path(icon_path).parent/'brand'/f'muhawwil-menu-{theme}.png'
 with Image.open(path) as source:image=source.convert('RGBA')
 image.thumbnail((106*RATIO,30*RATIO),Image.Resampling.LANCZOS)
 return image

def render_menu(icon_path,theme='light',selected=None,locale='ar'):
 palette=PALETTES.get(theme,PALETTES['light']);im=Image.new('RGBA',(WIDTH*RATIO,HEIGHT*RATIO));draw=ImageDraw.Draw(im)
 def box(values):return tuple(round(v*RATIO) for v in values)
 draw.rounded_rectangle(box((0,0,WIDTH-.5,HEIGHT-.5)),radius=12*RATIO,fill=palette['body'],outline=palette['line'],width=RATIO)
 lockup=menu_lockup(str(icon_path),theme)
 im.alpha_composite(lockup,((WIDTH-18)*RATIO-lockup.width,round((50*RATIO-lockup.height)/2)))
 draw.line(box((12,50,WIDTH-12,50)),fill=palette['line'],width=RATIO)
 for i,label in enumerate(('افتح','أغلق')):
  top,bottom=ROWS[i];background=palette['hover'] if selected==i else palette['body']
  if selected==i:
   draw.rounded_rectangle(box((6,top,WIDTH-6,bottom)),radius=7*RATIO,fill=background)
  im.paste(arabic_label(translate(label,locale),palette['ink'],background,locale=locale),((30 if locale=='ar' else 18)*RATIO,top*RATIO))
  center=(top+bottom)/2
  if i==0:
   draw.rounded_rectangle(box((160,center-6,174,center+6)),radius=2*RATIO,outline=palette['muted'],width=RATIO)
   draw.line(box((160,center-2,174,center-2)),fill=palette['muted'],width=RATIO)
  else:
   draw.line(box((162,center-4,172,center+4)),fill=palette['muted'],width=RATIO)
   draw.line(box((162,center+4,172,center-4)),fill=palette['muted'],width=RATIO)
 return im.resize((WIDTH,HEIGHT),Image.Resampling.LANCZOS)

class TrayPopup:
 def __init__(self,root,icon,on_open,on_close):
  self.root=root;self.icon=icon;self.actions=(on_open,on_close);self.window=None;self.active=False;self.selected=None;self.locale='ar'
 def show(self,x,y):
  import tkinter as tk
  from . import settings
  if self.window is None:
   self.window=tk.Toplevel(self.root);self.window.withdraw();self.window.overrideredirect(True);self.window.attributes('-topmost',True);self.window.attributes('-toolwindow',True);self.window.attributes('-transparentcolor',TRANSPARENT_KEY);self.window.configure(bg=TRANSPARENT_KEY);self.window.protocol('WM_DELETE_WINDOW',self.hide)
   self.canvas=tk.Canvas(self.window,width=WIDTH,height=HEIGHT,bg=TRANSPARENT_KEY,highlightthickness=0);self.canvas.pack()
   self.canvas.bind('<Motion>',lambda event:self.highlight(row_at(event.x,event.y)))
   self.canvas.bind('<Leave>',lambda event:self.highlight(None))
   self.canvas.bind('<ButtonRelease-1>',lambda event:self.activate(row_at(event.x,event.y)))
   self.window.bind('<Escape>',lambda event:self.hide())
   self.window.bind('<Down>',lambda event:self.step(1));self.window.bind('<Up>',lambda event:self.step(-1))
   self.window.bind('<Tab>',lambda event:self.step(-1 if event.state&1 else 1));self.window.bind('<Return>',lambda event:self.activate(self.selected));self.window.bind('<space>',lambda event:self.activate(self.selected))
   self.window.bind('<FocusOut>',lambda event:self.window.after_idle(self.check_focus))
  preferences=settings.load();self.locale=preferences.get('language','ar')
  self.theme=settings.appearance(preferences.get('theme'));self.selected=None;self.active=True;self.draw()
  user=C.WinDLL('user32',use_last_error=True)
  class INFO(C.Structure):_fields_=[('size',W.DWORD),('monitor',W.RECT),('work',W.RECT),('flags',W.DWORD)]
  user.MonitorFromPoint.argtypes=[W.POINT,W.DWORD];user.MonitorFromPoint.restype=W.HMONITOR;user.GetMonitorInfoW.argtypes=[W.HMONITOR,C.POINTER(INFO)]
  info=INFO();info.size=C.sizeof(info)
  work=(0,0,self.root.winfo_screenwidth(),self.root.winfo_screenheight())
  if user.GetMonitorInfoW(user.MonitorFromPoint(W.POINT(x,y),2),C.byref(info)):work=(info.work.left,info.work.top,info.work.right,info.work.bottom)
  left,top=popup_position(x,y,work);self.window.geometry(f'{WIDTH}x{HEIGHT}{left:+d}{top:+d}');self.window.deiconify();self.window.update_idletasks()
  user.GetAncestor.argtypes=[W.HWND,W.UINT];user.GetAncestor.restype=W.HWND;user.SetForegroundWindow.argtypes=[W.HWND]
  hwnd=user.GetAncestor(self.window.winfo_id(),2)
  user.SetWindowPos.argtypes=[W.HWND,W.HWND,C.c_int,C.c_int,C.c_int,C.c_int,W.UINT]
  user.SetWindowPos(hwnd,-1,left,top,WIDTH,HEIGHT,0x10|0x40)
  user.SetForegroundWindow(hwnd);self.window.focus_force();self.canvas.focus_set()
 def draw(self):
  from PIL import ImageTk
  image=native_surface(render_menu(self.icon,self.theme,self.selected,self.locale))
  if not hasattr(self,'photo'):
   self.photo=ImageTk.PhotoImage(image,master=self.window);self.canvas.create_image(0,0,anchor='nw',image=self.photo)
  else:self.photo.paste(image)
 def set_language(self,locale):
  if locale!=self.locale:
   self.locale=locale
   if self.active:self.draw()
 def set_theme(self,theme):
  if self.active and self.theme!=theme:
   self.theme=theme;self.draw()
 def highlight(self,index):
  if self.active and self.selected!=index:self.selected=index;self.draw()
 def step(self,direction):
  self.highlight((0 if direction>0 else 1) if self.selected is None else (self.selected+direction)%2)
  return 'break'
 def activate(self,index):
  if self.active and index in (0,1):self.hide();self.root.after_idle(self.actions[index])
 def check_focus(self):
  if not self.active:return
  focus=self.window.focus_displayof()
  if focus is None or not (focus==self.window or str(focus).startswith(str(self.window)+'.')):self.hide()
 def hide(self):
  self.active=False
  if self.window is not None:self.window.withdraw()
 def close(self):
  self.active=False
  if self.window is not None:self.window.destroy();self.window=None
