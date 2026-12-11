"""Local timeline editing: independent source ranges, crop, speed and audio per shot."""
from pathlib import Path
import math,os,queue,subprocess,tempfile,threading,time
from . import registry
from .engines import ConversionError
from .extended import probe,command

FPS=30
VIDEO_INPUTS={'mp4','mov','mkv','webm','avi','wmv'}

def numeric(value,low,high,label):
 try:value=float(value)
 except (TypeError,ValueError):raise ConversionError(f'قيمة {label} غير صالحة.')
 if not math.isfinite(value) or not low<=value<=high:raise ConversionError(f'قيمة {label} خارج النطاق المسموح.')
 return value

def describe(data,strict=False):
 streams=data.get('streams',[]);video=next((s for s in streams if s.get('codec_type')=='video' and not s.get('disposition',{}).get('attached_pic')),None)
 if not video:return dict(hasVideo=False,hasAudio=any(s.get('codec_type')=='audio' for s in streams))
 width=int(video.get('width') or 0);height=int(video.get('height') or 0)
 if strict and (not 2<=width<=16384 or not 2<=height<=16384 or width*height>40_000_000):raise ConversionError('أبعاد الفيديو أكبر من الحد المسموح.')
 try:a,b=map(float,video.get('sample_aspect_ratio','1:1').split(':'));sar=a/b if b and a else 1
 except (ValueError,ZeroDivisionError):sar=1
 if not math.isfinite(sar) or not .1<=sar<=10:sar=1
 rotation=next((float(s.get('rotation',0)) for s in video.get('side_data_list',[]) if 'rotation' in s),float(video.get('tags',{}).get('rotate',0)))
 if round(rotation/90)%2:width,height=height,width*sar
 else:width*=sar
 width=max(2,int(width)//2*2);height=max(2,int(height)//2*2)
 if strict and (max(width,height)>16384 or width*height>40_000_000):raise ConversionError('أبعاد عرض الفيديو أكبر من الحد المسموح.')
 duration=float(video.get('duration') or data.get('format',{}).get('duration') or 0)
 if strict and (not math.isfinite(duration) or not 0<duration<=3600):raise ConversionError('اختر فيديو بمدة لا تتجاوز ساعة.')
 return dict(hasVideo=True,hasAudio=any(s.get('codec_type')=='audio' for s in streams),width=width,height=height,duration=duration,fps=FPS)

def info(file):
 if file['format'] not in VIDEO_INPUTS:raise ConversionError('اختر ملف فيديو مناسبًا للتحرير.')
 result=describe(probe(file['path']),True)
 if not result['hasVideo']:raise ConversionError('الملف يحتوي صوتًا فقط. اختر فيديو.')
 return result

def crop_pixels(crop,width,height):
 if not isinstance(crop,dict):raise ConversionError('منطقة قص الفيديو غير صالحة.')
 x=numeric(crop.get('x',0),0,1,'القص');y=numeric(crop.get('y',0),0,1,'القص');w=numeric(crop.get('w',1),.000001,1,'القص');h=numeric(crop.get('h',1),.000001,1,'القص')
 if x+w>1.000001 or y+h>1.000001 or w*width<2 or h*height<2:raise ConversionError('منطقة القص خارج حدود الفيديو.')
 cw=min(width,max(2,int(width*w)//2*2));ch=min(height,max(2,int(height*h)//2*2))
 return dict(x=min(width-cw,int(width*x)//2*2),y=min(height-ch,int(height*y)//2*2),w=cw,h=ch)

def canvas_size(width,height):
 scale=min(1,3840/max(width,height),math.sqrt(8_294_400/(width*height)))
 return max(2,int(width*scale)//2*2),max(2,int(height*scale)//2*2)

def plan(files,options):
 clips=options.get('clips');mode=options.get('mode','merge')
 if mode not in {'merge','parts'} or not isinstance(clips,list) or not 1<=len(clips)<=64:raise ConversionError('اختر من لقطة واحدة إلى 64 لقطة للحفظ.')
 sources={file.get('id'):file for file in files}
 if None in sources or len(sources)!=len(files):raise ConversionError('ملفات المقاطع غير صالحة.')
 details={};result=[]
 for clip in clips:
  if not isinstance(clip,dict) or clip.get('fileId') not in sources:raise ConversionError('إحدى اللقطات تشير لملف غير محدد.')
  fid=clip['fileId'];file=sources[fid]
  if fid not in details:details[fid]=info(file)
  meta=details[fid];start=numeric(clip.get('start',0),0,meta['duration'],'بداية الفيديو');end=numeric(clip.get('end',meta['duration']),0,meta['duration']+.001,'نهاية الفيديو');end=min(end,meta['duration'])
  speed=numeric(clip.get('speed',1),.25,4,'السرعة')
  if end-start<1/FPS*speed-.000001:raise ConversionError('نهاية اللقطة لازم تكون بعد بدايتها بإطار واحد على الأقل.')
  frames=max(1,math.floor((end-start)/speed*FPS+.5));duration=frames/FPS
  audio=clip.get('audio','normal')
  if audio not in {'normal','mute','custom'}:raise ConversionError('خيار صوت اللقطة غير صالح.')
  gain=0 if audio=='mute' else numeric(clip.get('volume',100),0,200,'الصوت')/100 if audio=='custom' else 1
  crop=crop_pixels(clip.get('crop',dict(x=0,y=0,w=1,h=1)),meta['width'],meta['height'])
  result.append(dict(file=file,meta=meta,start=start,end=end,speed=speed,frames=frames,duration=duration,gain=gain,crop=crop))
 if sum(item['duration'] for item in result)>3600:raise ConversionError('مدة النتيجة تتجاوز ساعة. قلّل المقاطع.')
 return result,mode

def tempo(speed):
 filters=[]
 while speed>2.000001:filters.append('atempo=2');speed/=2
 while speed<.499999:filters.append('atempo=0.5');speed*=2
 filters.append(f'atempo={speed:.9g}');return ','.join(filters)

def render_command(args,duration,progress):
 """Read FFmpeg time progress with a bounded reader; cancellation uses the job process tree."""
 flags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0
 with tempfile.TemporaryFile() as errors:
  proc=subprocess.Popen(list(map(str,args))+['-progress','pipe:1','-nostats'],stdout=subprocess.PIPE,stderr=errors,creationflags=flags)
  lines=queue.Queue()
  def read():
   for line in proc.stdout:lines.put(line.decode('utf-8','replace').strip())
  reader=threading.Thread(target=read,daemon=True);reader.start();deadline=time.monotonic()+600
  try:
   while proc.poll() is None or not lines.empty():
    if time.monotonic()>deadline:proc.kill();raise ConversionError('استغرق حفظ الفيديو وقتًا طويلًا. قلّل المقاطع أو مدتها.')
    try:line=lines.get(timeout=.2)
    except queue.Empty:continue
    if line.startswith('out_time_us='):
     try:progress(min(.99,max(0,float(line.split('=',1)[1])/1_000_000/max(duration,.001))))
     except ValueError:pass
   if proc.wait():
    errors.seek(0);diagnostic=errors.read()[-2400:].decode('utf-8','replace')
    raise ConversionError('تعذّر حفظ الفيديو بهذه الإعدادات. جرّب تقليل القص أو المقاطع.') from RuntimeError(diagnostic)
   progress(1)
  finally:
   if proc.poll() is None:proc.kill()
   proc.wait();reader.join(timeout=2);proc.stdout.close()

def segment(item,target,width,height,progress):
 duration=item['duration'];span=item['end']-item['start'];crop=item['crop'];speed=item['speed']
 args=[registry.FFMPEG,'-nostdin','-v','error','-threads','2','-protocol_whitelist','file,pipe','-ss',f"{item['start']:.9f}",'-i',item['file']['path']]
 if not item['meta']['hasAudio']:args+=['-f','lavfi','-i','anullsrc=r=48000:cl=stereo']
 vf=f"trim=duration={span:.9f},setpts=(PTS-STARTPTS)/{speed:.9g},scale={item['meta']['width']}:{item['meta']['height']},setsar=1,crop={crop['w']}:{crop['h']}:{crop['x']}:{crop['y']},scale={width}:{height}:force_original_aspect_ratio=decrease:force_divisible_by=2,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps={FPS},tpad=stop_mode=clone:stop_duration=0.1,trim=duration={duration:.9f},setpts=PTS-STARTPTS"
 af=f"atrim=duration={span:.9f},asetpts=PTS-STARTPTS,{tempo(speed)}" if item['meta']['hasAudio'] else 'asetpts=PTS-STARTPTS'
 if item['gain']!=1:af+=f",volume={item['gain']:.9g}"
 af+=f',aresample=48000:async=1:first_pts=0,apad,atrim=duration={duration:.9f},asetpts=PTS-STARTPTS'
 args+=['-map','0:v:0','-map','0:a:0' if item['meta']['hasAudio'] else '1:a:0','-vf',vf,'-af',af,'-t',f'{duration:.9f}','-c:v','libx264','-preset','fast','-crf','20','-bf','0','-pix_fmt','yuv420p','-c:a','aac','-b:a','192k','-ac','2','-ar','48000','-threads','2','-map_metadata','-1','-movflags','+faststart','-y',target]
 render_command(args,duration,progress)

def edit(files,options,work,dest,progress):
 items,mode=plan(files,options);folder=Path(tempfile.mkdtemp(prefix='video-edit-',dir=work));targets=[]
 main_width,main_height=canvas_size(items[0]['crop']['w'],items[0]['crop']['h'])
 for index,item in enumerate(items):
  width,height=(main_width,main_height) if mode=='merge' else canvas_size(item['crop']['w'],item['crop']['h'])
  target=folder/f'segment-{index:03}.mp4';segment(item,target,width,height,lambda amount:progress((index+amount)/len(items)*85));targets.append(target)
  if target.stat().st_size>256*1024*1024:raise ConversionError('حجم النتيجة أكبر من المسموح. قلّل مدة اللقطة.')
 if mode=='parts':
  import shutil
  for index,(item,target) in enumerate(zip(items,targets)):
   stem=Path(item['file']['name']).stem+(f'-part-{index+1}' if len(items)>1 else '');shutil.copyfile(target,dest(stem,'mp4'))
 elif len(targets)==1:
  import shutil
  shutil.copyfile(targets[0],dest(Path(items[0]['file']['name']).stem,'mp4'))
 else:
  listing=folder/'sequence.txt';listing.write_text(''.join(f"file '{target.name}'\nduration {item['duration']:.9f}\n" for target,item in zip(targets,items)),encoding='utf-8')
  # Keep video PTS at zero: the concat demuxer also sees AAC's negative priming PTS.
  # FFmpeg's default input shift would otherwise delay copied video by one AAC frame.
  args=[registry.FFMPEG,'-nostdin','-v','error','-copyts','-protocol_whitelist','file,pipe','-f','concat','-safe','1','-i',listing]
  for target in targets:args+=['-threads','1','-i',target]
  filters=[f"[{index+1}:a:0]atrim=duration={item['duration']:.9f},asetpts=PTS-STARTPTS[a{index}]" for index,item in enumerate(items)]
  filters.append(''.join(f'[a{index}]' for index in range(len(items)))+f'concat=n={len(items)}:v=0:a=1[audio]')
  total=sum(item['duration'] for item in items);args+=['-filter_complex_threads','2','-filter_complex',';'.join(filters),'-map','0:v:0','-map','[audio]','-c:v','copy','-c:a','aac','-b:a','192k','-ar','48000','-ac','2','-t',f'{total:.9f}','-map_metadata','-1','-movflags','+faststart','-y',dest(Path(items[0]['file']['name']).stem,'mp4')]
  render_command(args,total,lambda amount:progress(85+amount*10))
 progress(95)
 notes=['حُفظت اللقطات كملفات منفصلة.' if mode=='parts' else 'حُفظ الفيديو بترتيب اللقطات في الخط الزمني.']
 if len({(item['crop']['w'],item['crop']['h']) for item in items})>1 and mode=='merge':notes.append('حُفظت نسب المقاطع المختلفة داخل إطار اللقطة الأولى، دون تمديد.')
 return notes

def prepare(file,folder):
 meta=info(file);target=Path(folder)/'video-preview.mp4';temp=Path(folder)/'video-preview.tmp.mp4'
 scale=min(1,960/max(meta['width'],meta['height']));width=max(2,int(meta['width']*scale)//2*2);height=max(2,int(meta['height']*scale)//2*2)
 command([registry.FFMPEG,'-nostdin','-v','error','-threads','2','-protocol_whitelist','file,pipe','-i',file['path'],'-map','0:v:0','-map','0:a:0?','-vf',f"scale={width}:{height},setsar=1,fps=30",'-c:v','libx264','-preset','veryfast','-crf','28','-pix_fmt','yuv420p','-c:a','aac','-b:a','128k','-ac','2','-ar','48000','-threads','2','-map_metadata','-1','-movflags','+faststart','-y',temp],120)
 temp.replace(target);return meta
