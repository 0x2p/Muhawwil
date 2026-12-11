"""GSAP object tweens over a local pipe; Tk retains the native desktop window."""
import json,queue,subprocess,threading,os
from .registry import ROOT,NODE
class GsapMotion:
 def __init__(self):
  self.frames=queue.Queue(maxsize=2);self.generation=0;self.failed=False
  self.notice_frames=queue.Queue(maxsize=2);self.notice_generation=0
  self.process=subprocess.Popen([NODE,str(ROOT/'app'/'wheel-gsap.cjs')],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,encoding='utf-8',bufsize=1,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
  threading.Thread(target=self.read,daemon=True).start()
 def read(self):
  try:
   for line in self.process.stdout:
    frame=json.loads(line)
    target=self.notice_frames if frame.get('channel')=='notice' else self.frames
    try:target.put_nowait(frame)
    except queue.Full:
     try:target.get_nowait()
     except queue.Empty:pass
     try:target.put_nowait(frame)
     except queue.Full:pass
  except (OSError,ValueError):pass
  finally:self.failed=True
 def send(self,count,index=None,reset=False,reduced=False,opening=False):
  self.generation+=1
  self.process.stdin.write(json.dumps({'count':count,'index':index,'reset':reset,'reduced':reduced,'generation':self.generation,'open':opening})+'\n');self.process.stdin.flush()
 def latest_frame(self):
  latest=None
  try:
   while True:
    frame=self.frames.get_nowait()
    if frame.get('generation')==self.generation:latest=frame
  except queue.Empty:return latest
 def latest(self):
  frame=self.latest_frame();return frame['weights'] if frame is not None else None
 def send_notice(self,visible,reset=False,reduced=False):
  self.notice_generation+=1
  self.process.stdin.write(json.dumps({'notice':True,'visible':visible,'reset':reset,'reduced':reduced,'generation':self.notice_generation})+'\n');self.process.stdin.flush()
  return self.notice_generation
 def latest_notice_frame(self):
  latest=None
  try:
   while True:
    frame=self.notice_frames.get_nowait()
    if frame.get('generation')==self.notice_generation:latest=frame
  except queue.Empty:return latest
 def stop(self):self.send(0,reset=True,reduced=True)
 def close(self):
  if self.process.poll() is None:
   self.process.stdin.close()
   try:self.process.wait(timeout=2)
   except subprocess.TimeoutExpired:self.process.kill();self.process.wait()
  for stream in [self.process.stdout]:stream.close()
