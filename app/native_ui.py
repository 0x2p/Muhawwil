"""Native Windows UI: no browser, HTTP page, or WebView runtime."""
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
from pathlib import Path
import os,threading,queue,time
from . import settings,history
from .registry import capabilities,ROOT
from .wheel_model import extension
from .wheel_jobs import convert_drop
BG='#F5F4F9';INK='#241D39';PRIMARY='#5B3EE4'
class NativeApp:
 def __init__(self):
  self.root=tk.Tk();self.root.title('Muhawwil');self.root.geometry('1000x720');self.root.minsize(900,640);self.root.configure(bg=BG);self.root.iconbitmap(str(ROOT/'public'/'Muhawwil.ico'))
  self.files=[];self.tools=capabilities();self.events=queue.Queue();self.busy=False;self.rows=[]
  style=ttk.Style(self.root);style.theme_use('clam');style.configure('.',font=('Segoe UI',11));style.configure('TFrame',background=BG);style.configure('TLabel',background=BG,foreground=INK);style.configure('Title.TLabel',font=('Segoe UI',20,'bold'));style.configure('TButton',padding=(14,9));style.configure('Primary.TButton',background=PRIMARY,foreground='white');style.map('Primary.TButton',background=[('active','#4930C4')]);style.configure('Treeview',rowheight=34,font=('Segoe UI',10));style.configure('Treeview.Heading',font=('Segoe UI',10,'bold'))
  menu=tk.Menu(self.root);file=tk.Menu(menu,tearoff=False);file.add_command(label='إضافة ملفات…',command=self.pick);file.add_command(label='مجلد الحفظ…',command=lambda:self.view('settings'));file.add_separator();file.add_command(label='إغلاق النافذة',command=self.close);menu.add_cascade(label='ملف',menu=file);help_menu=tk.Menu(menu,tearoff=False);help_menu.add_command(label='عن Muhawwil',command=lambda:messagebox.showinfo('Muhawwil','مُحوّل\nحدد ملفًا واضغط Shift مطولًا لفتح العجلة.\nيبقى البرنامج في الخلفية حتى Close من أيقونة الساعة.'));menu.add_cascade(label='مساعدة',menu=help_menu);self.root.config(menu=menu)
  side=tk.Frame(self.root,bg='white',width=190);side.pack(side='right',fill='y');side.pack_propagate(False)
  self.logo=tk.PhotoImage(file=str(ROOT/'public'/'icon-192.png')).subsample(3);tk.Label(side,image=self.logo,bg='white').pack(pady=(28,6));tk.Label(side,text='مُحوّل',font=('Segoe UI',21,'bold'),bg='white',fg=INK).pack(pady=(0,24))
  self.nav={}
  for label,name in [('تحويل الملفات','convert'),('سجل الملفات','history'),('الإعدادات','settings')]:
   button=tk.Button(side,text=label,anchor='e',font=('Segoe UI',11),bg='white',fg=INK,relief='flat',padx=16,pady=12,command=lambda n=name:self.view(n));button.pack(fill='x',padx=12,pady=3);self.nav[name]=button
  self.content=ttk.Frame(self.root,padding=28);self.content.pack(fill='both',expand=True);self.pages={}
  self.convert_page();self.history_page();self.settings_page();self.view('convert');self.root.protocol('WM_DELETE_WINDOW',self.close);self.root.after(100,self.poll)
 def page(self,name,title):
  page=ttk.Frame(self.content);self.pages[name]=page;ttk.Label(page,text=title,style='Title.TLabel',anchor='e').pack(fill='x',pady=(0,22));return page
 def view(self,name):
  for key,page in self.pages.items():page.pack_forget();self.nav[key].configure(bg='#EDE8FF' if key==name else 'white',fg=PRIMARY if key==name else INK)
  self.pages[name].pack(fill='both',expand=True)
  if name=='history':self.refresh_history()
 def convert_page(self):
  p=self.page('convert','تحويل الملفات');bar=ttk.Frame(p);bar.pack(fill='x',pady=(0,12));ttk.Button(bar,text='إضافة ملفات',style='Primary.TButton',command=self.pick).pack(side='right');ttk.Button(bar,text='إزالة المحدد',command=self.remove).pack(side='right',padx=8);ttk.Button(bar,text='↑',width=3,command=lambda:self.move(-1)).pack(side='left');ttk.Button(bar,text='↓',width=3,command=lambda:self.move(1)).pack(side='left')
  self.filelist=ttk.Treeview(p,columns=('name','type'),show='headings',height=7);self.filelist.heading('name',text='اسم الملف');self.filelist.heading('type',text='الصيغة');self.filelist.column('name',width=450,anchor='e');self.filelist.column('type',width=90,anchor='center');self.filelist.pack(fill='both',expand=True)
  form=ttk.Frame(p);form.pack(fill='x',pady=20);ttk.Label(form,text='الأداة').pack(anchor='e');self.tool=ttk.Combobox(form,state='readonly');self.tool.pack(fill='x',pady=(6,12));self.tool.bind('<<ComboboxSelected>>',lambda e:self.formats());ttk.Label(form,text='الصيغة الجديدة').pack(anchor='e');self.format=ttk.Combobox(form,state='readonly');self.format.pack(fill='x',pady=6)
  self.tip=ttk.Label(form,text='الاسم الأصلي محفوظ؛ عند تكراره تُضاف أرقام لتجنب الاستبدال.',wraplength=620,anchor='e');self.tip.pack(fill='x',pady=8)
  self.extra=ttk.Frame(p);self.extra_values={}
  labels=[('العرض','width'),('الارتفاع','height'),('الجودة','quality'),('دقة PDF','dpi'),('الصفحات','pages')]
  for column,(label,key) in enumerate(labels):
   ttk.Label(self.extra,text=label).grid(row=0,column=column,padx=5);value=tk.StringVar();self.extra_values[key]=value;ttk.Entry(self.extra,textvariable=value,width=10,justify='right').grid(row=1,column=column,padx=5)
  self.show_extra=tk.BooleanVar();ttk.Checkbutton(p,text='خيارات إضافية',variable=self.show_extra,command=lambda:self.extra.pack(fill='x',pady=10) if self.show_extra.get() else self.extra.pack_forget()).pack(anchor='e',pady=5)
  self.convert_button=ttk.Button(p,text='حوّل الملفات',style='Primary.TButton',command=self.start);self.convert_button.pack(anchor='e');self.progress=ttk.Progressbar(p,mode='indeterminate');self.progress.pack(fill='x',pady=12);self.status=ttk.Label(p,text='',anchor='e',wraplength=650);self.status.pack(fill='x');self.refresh_files()
 def pick(self):
  if self.busy:return
  values=filedialog.askopenfilenames(parent=self.root,title='اختر الملفات')
  for path in values:
   if path not in self.files:self.files.append(path)
  self.refresh_files()
 def remove(self):
  if self.busy:return
  indices=sorted([int(x) for x in self.filelist.selection()],reverse=True)
  for i in indices:self.files.pop(i)
  self.refresh_files()
 def move(self,step):
  if self.busy:return
  selected=self.filelist.selection()
  if len(selected)!=1:return
  index=int(selected[0]);target=index+step
  if 0<=target<len(self.files):self.files[index],self.files[target]=self.files[target],self.files[index];self.refresh_files();self.filelist.selection_set(str(target))
 def refresh_files(self):
  self.filelist.delete(*self.filelist.get_children())
  for i,path in enumerate(self.files):self.filelist.insert('', 'end',iid=str(i),values=(Path(path).name,extension(path).upper()))
  types={extension(p) for p in self.files};self.available=[t for t in self.tools if '*' in t['inputs'] or types.issubset(set(t['inputs']))];self.tool['values']=[t['label'] for t in self.available]
  if self.available:self.tool.current(0)
  self.formats()
 def formats(self):
  index=self.tool.current();outputs=self.available[index]['outputs'] if 0<=index<len(self.available) else [];self.format['values']=[x.upper() for x in outputs]
  if outputs:self.format.current(0)
 def start(self):
  if self.busy or not self.files:return
  if len(self.files)>30:messagebox.showerror('الملفات','الحد الأقصى 30 ملفًا.');return
  t=self.available[self.tool.current()];fmt=self.format.get().lower();self.busy=True;self.convert_button.state(['disabled']);self.progress.start(15)
  threading.Thread(target=self.work,args=(list(self.files),{'tool':t['id'],'format':fmt,'options':{k:v.get() for k,v in self.extra_values.items() if v.get()}}),daemon=True).start()
 def work(self,paths,choice):
  try:
   job=convert_drop(paths,choice,lambda text:self.events.put(('status',text)));self.events.put(('status','تم الحفظ: '+str(Path(job['savedPaths'][0]).parent)))
  except Exception as exc:self.events.put(('status',str(exc)))
  finally:self.events.put(('done',None))
 def poll(self):
  try:
   while True:
    kind,text=self.events.get_nowait()
    if kind=='status':self.status.configure(text=text)
    elif kind=='done':self.busy=False;self.convert_button.state(['!disabled']);self.progress.stop()
  except queue.Empty:pass
  self.root.after(100,self.poll)
 def history_page(self):
  p=self.page('history','سجل الملفات');self.search=tk.StringVar();entry=ttk.Entry(p,textvariable=self.search,justify='right');entry.pack(fill='x',pady=(0,12));self.search.trace_add('write',lambda *a:self.refresh_history());self.historylist=ttk.Treeview(p,columns=('date','file','format'),show='headings');
  for key,label,width in [('date','التاريخ',140),('file','الملف',350),('format','الصيغة',80)]:self.historylist.heading(key,text=label);self.historylist.column(key,width=width,anchor='e')
  self.historylist.pack(fill='both',expand=True);self.historylist.bind('<Double-1>',lambda e:self.open_history());ttk.Button(p,text='فتح النتيجة',command=self.open_history).pack(anchor='e',pady=14)
 def refresh_history(self):
  if not hasattr(self,'historylist'):return
  self.historylist.delete(*self.historylist.get_children());q=self.search.get().casefold();self.rows=[]
  for item in history.entries():
   name='، '.join(item.get('inputNames') or [item.get('label','')])
   if q and q not in name.casefold():continue
   self.rows.append(item);self.historylist.insert('', 'end',iid=str(len(self.rows)-1),values=(time.strftime('%Y-%m-%d %H:%M',time.localtime(item['completed'])),name,item['format'].upper()))
 def open_history(self):
  selected=self.historylist.selection()
  if not selected:return
  try:os.startfile(history.result_path(self.rows[int(selected[0])]['id'],0))
  except Exception as exc:messagebox.showerror('فتح النتيجة',str(exc))
 def settings_page(self):
  p=self.page('settings','الإعدادات');ttk.Label(p,text='مجلد حفظ النتائج',anchor='e').pack(fill='x');self.folder=tk.StringVar(value=settings.load()['outputDirectory']);ttk.Entry(p,textvariable=self.folder,state='readonly').pack(fill='x',pady=12);ttk.Button(p,text='اختيار مجلد…',command=self.choose_folder).pack(anchor='e');ttk.Label(p,text='يُطبّق المجلد بعد الحفظ على التحويلات التالية.',anchor='e').pack(fill='x',pady=20);ttk.Button(p,text='حفظ الإعدادات',style='Primary.TButton',command=self.save).pack(anchor='e')
 def choose_folder(self):
  folder=filedialog.askdirectory(parent=self.root,initialdir=self.folder.get(),title='مجلد حفظ النتائج')
  if folder:self.folder.set(folder)
 def save(self):
  try:settings.save(self.folder.get());messagebox.showinfo('الإعدادات','تم حفظ الإعدادات.')
  except Exception as exc:messagebox.showerror('الإعدادات',str(exc))
 def close(self):
  if self.busy:self.root.iconify()
  else:self.root.destroy()
 def run(self):self.root.mainloop()
def main():NativeApp().run()
