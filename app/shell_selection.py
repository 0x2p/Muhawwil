"""Desktop/Explorer selection query, scoped to the foreground shell surface."""
import json,subprocess,threading,queue,time
SHELL_CLASSES={'CabinetWClass','ExploreWClass','Progman','WorkerW'}
def selection_script(hwnd,desktop=False):
 prefix='[Console]::OutputEncoding=[System.Text.UTF8Encoding]::new(); $s=New-Object -ComObject Shell.Application; '
 if desktop:
  query='$h=0; $v=$s.Windows().FindWindowSW(0,0,8,[ref]$h,1); if($v){ @($v.Document.SelectedItems() | ForEach-Object { $_.Path }) | ConvertTo-Json -Compress }'
 else:
  query='$v=@($s.Windows() | Where-Object { $_.HWND -eq '+str(int(hwnd))+' }); if($v.Count){ @($v[0].Document.SelectedItems() | ForEach-Object { $_.Path }) | ConvertTo-Json -Compress }'
 return prefix+query

def selected_paths(hwnd,desktop=False):
 result=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',selection_script(hwnd,desktop)],capture_output=True,timeout=5,creationflags=subprocess.CREATE_NO_WINDOW)
 try:
  data=json.loads(result.stdout.decode('utf-8-sig'));return [data] if isinstance(data,str) else data if isinstance(data,list) else []
 except (ValueError,UnicodeError):return []


def resident_script():
 """One STA PowerShell host; fresh selection only when explicitly requested."""
 return r"""[Console]::InputEncoding=[System.Text.UTF8Encoding]::new();
[Console]::OutputEncoding=[System.Text.UTF8Encoding]::new();
$ErrorActionPreference='Stop'; $s=New-Object -ComObject Shell.Application;
[Console]::Out.WriteLine('{"ready":true}'); [Console]::Out.Flush();
while($null -ne ($line=[Console]::In.ReadLine())) {
 try {
  $r=ConvertFrom-Json -InputObject $line; $v=$null;
  if($r.desktop){$h=0; $v=$s.Windows().FindWindowSW(0,0,8,[ref]$h,1)}
  else{$views=@($s.Windows() | Where-Object { $_.HWND -eq [long]$r.hwnd }); if($views.Count){$v=$views[0]}}
  $paths=@(); if($v){$paths=@($v.Document.SelectedItems() | ForEach-Object { $_.Path })}
  $reply=@{id=$r.id;paths=$paths}
 } catch {$reply=@{id=$r.id;paths=@()}}
 [Console]::Out.WriteLine((ConvertTo-Json -InputObject $reply -Compress)); [Console]::Out.Flush();
}"""

class ShellSelection:
 """Prewarmed query pipe: no shell startup on each press and no selection polling."""
 def __init__(self):
  self.lock=threading.Lock();self.ready=threading.Event();self.responses=queue.Queue();self.sequence=0;self.failed=False
  self.process=subprocess.Popen(['powershell.exe','-NoProfile','-NonInteractive','-Sta','-Command',resident_script()],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,encoding='utf-8',bufsize=1,creationflags=subprocess.CREATE_NO_WINDOW)
  threading.Thread(target=self.read,daemon=True).start()
 def read(self):
  try:
   for line in self.process.stdout:
    message=json.loads(line.lstrip('\ufeff'))
    if message.get('ready'):self.ready.set()
    else:self.responses.put(message)
  except (OSError,ValueError):pass
  finally:self.failed=True;self.ready.set()
 def selected_paths(self,hwnd,desktop=False,timeout=1.5):
  with self.lock:
   if not self.ready.wait(timeout) or self.failed:raise OSError('Selection helper is unavailable')
   self.sequence+=1;identifier=self.sequence
   self.process.stdin.write(json.dumps({'id':identifier,'hwnd':int(hwnd),'desktop':bool(desktop)})+'\n');self.process.stdin.flush()
   end=time.monotonic()+timeout
   while True:
    try:message=self.responses.get(timeout=max(.001,end-time.monotonic()))
    except queue.Empty:raise TimeoutError('Selection query timed out') from None
    if message.get('id')==identifier:
     paths=message.get('paths',[]);return [value for value in paths if isinstance(value,str)]
    if time.monotonic()>=end:raise TimeoutError('Selection query timed out')
 def close(self):
  if self.process.poll() is None:
   try:self.process.stdin.close()
   except OSError:pass
   try:self.process.wait(timeout=.75)
   except subprocess.TimeoutExpired:self.process.kill();self.process.wait()
  self.process.stdout.close()
