import hashlib,json,subprocess,tempfile,unittest
from pathlib import Path
from app import registry
from app.engines import convert,inspect_file,ConversionError
from app.extended import command,probe
from app import video_editor as video
import numpy as np

@unittest.skipUnless(registry.FFMPEG,'FFmpeg unavailable')
class VideoEditorTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.temp=tempfile.TemporaryDirectory(dir=registry.ROOT/'test-results');cls.root=Path(cls.temp.name)
  cls.source=cls.root/'source.mp4';cls.silent=cls.root/'silent.mp4'
  command([registry.FFMPEG,'-v','error','-f','lavfi','-i','testsrc2=size=320x180:rate=30:duration=6','-f','lavfi','-i','sine=frequency=500:sample_rate=48000:duration=6','-c:v','libx264','-preset','ultrafast','-crf','18','-c:a','aac','-ac','2','-ar','48000','-y',cls.source],30)
  command([registry.FFMPEG,'-v','error','-f','lavfi','-i','color=c=red:size=180x320:rate=30:duration=2','-c:v','libx264','-preset','ultrafast','-y',cls.silent],30)
  cls.file=inspect_file(cls.source,cls.source.name)|{'id':'a'*32,'path':str(cls.source)};cls.other=inspect_file(cls.silent,cls.silent.name)|{'id':'b'*32,'path':str(cls.silent)}
 @classmethod
 def tearDownClass(cls):cls.temp.cleanup()
 def clip(self,start=0,end=6,**extra):return dict(fileId=self.file['id'],start=start,end=end,speed=1,audio='normal',volume=100,crop=dict(x=0,y=0,w=1,h=1))|extra
 def output(self,clips,mode='merge',files=None):
  folder=Path(tempfile.mkdtemp(dir=self.root));progress=[]
  result,notes=convert(files or [self.file],'video_edit','mp4',{'mode':mode,'clips':clips},folder/'out',progress.append)
  self.assertTrue(all(0<=p<=100 for p in progress));self.assertTrue(notes);return result
 def audio(self,path):
  proc=subprocess.run([str(registry.FFMPEG),'-v','error','-i',str(path),'-vn','-ac','1','-ar','48000','-f','f32le','pipe:1'],stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True,creationflags=subprocess.CREATE_NO_WINDOW)
  return np.frombuffer(proc.stdout,dtype='<f4')
 def rms(self,samples,start,end):return float(np.sqrt(np.mean(samples[int(start*48000):int(end*48000)]**2)))
 def test_independent_shot_audio_normal_muted_custom_and_exact_duration(self):
  before=hashlib.sha256(self.source.read_bytes()).digest();result=self.output([self.clip(0,2),self.clip(2,4,audio='mute'),self.clip(4,6,audio='custom',volume=25)])[0]
  source=self.audio(self.source);audio=self.audio(result);baseline=self.rms(source,.5,1.5)
  self.assertAlmostEqual(self.rms(audio,.5,1.5)/baseline,1,delta=.04)
  self.assertLess(self.rms(audio,2.5,3.5),.0001)
  self.assertAlmostEqual(self.rms(audio,4.5,5.5)/baseline,.25,delta=.02)
  data=probe(result);v=next(s for s in data['streams'] if s['codec_type']=='video');self.assertEqual(int(v['nb_frames']),180);self.assertAlmostEqual(float(data['format']['duration']),6,delta=.001);self.assertAlmostEqual(float(v['start_time']),0,delta=.001)
  self.assertEqual(result.name,'source.mp4');self.assertEqual(hashlib.sha256(self.source.read_bytes()).digest(),before)
 def test_trim_speed_crop_and_parts_export(self):
  outputs=self.output([self.clip(1,4,speed=2,crop=dict(x=.25,y=0,w=.5,h=1)),self.clip(4,6,audio='mute')],'parts')
  self.assertEqual([p.name for p in outputs],['source-part-1.mp4','source-part-2.mp4'])
  first=probe(outputs[0]);v=next(s for s in first['streams'] if s['codec_type']=='video')
  self.assertEqual((v['width'],v['height']),(160,180));self.assertEqual(int(v['nb_frames']),45);self.assertAlmostEqual(float(first['format']['duration']),1.5,delta=.04)
  def frame(path,start):
   result=subprocess.run([str(registry.FFMPEG),'-v','error','-ss',str(start),'-i',str(path),'-frames:v','1','-f','rawvideo','-pix_fmt','rgb24','pipe:1'],stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True,creationflags=subprocess.CREATE_NO_WINDOW);return np.frombuffer(result.stdout,dtype=np.uint8)
  expected=frame(self.source,1).reshape(180,320,3)[:,80:240];actual=frame(outputs[0],0).reshape(180,160,3);self.assertLess(float(np.abs(expected.astype(float)-actual).mean()),8)
  audio=self.audio(outputs[0])[12000:60000];spectrum=np.abs(np.fft.rfft(audio));peak=np.fft.rfftfreq(len(audio),1/48000)[spectrum.argmax()];self.assertAlmostEqual(peak,500,delta=3)
  self.assertLess(self.rms(self.audio(outputs[1]),.4,1.6),.0001)
 def test_merge_mixed_size_silent_source_is_padded_and_frame_aligned(self):
  result=self.output([self.clip(0,1,speed=.5),self.clip(0,2,fileId=self.other['id'])],files=[self.file,self.other])[0]
  data=probe(result);v=next(s for s in data['streams'] if s['codec_type']=='video');a=next(s for s in data['streams'] if s['codec_type']=='audio')
  self.assertEqual((v['width'],v['height']),(320,180));self.assertEqual(int(v['nb_frames']),120);self.assertEqual(a['sample_rate'],'48000');self.assertEqual(a['channels'],2);self.assertAlmostEqual(float(v['start_time']),0,delta=.001);self.assertAlmostEqual(float(data['format']['duration']),4,delta=.001)
  self.assertLess(self.rms(self.audio(result),2.4,3.7),.0001)
  frame=subprocess.run([str(registry.FFMPEG),'-v','error','-ss','3','-i',str(result),'-frames:v','1','-f','rawvideo','-pix_fmt','rgb24','pipe:1'],stdout=subprocess.PIPE,check=True,creationflags=subprocess.CREATE_NO_WINDOW).stdout
  image=np.frombuffer(frame,dtype=np.uint8).reshape(180,320,3);self.assertLess(int(image[90,10].max()),10);self.assertGreater(int(image[90,160,0]),220)
  # Fractional cuts must not inherit the concat demuxer's AAC priming offset.
  fractional=self.output([self.clip(0,1.017),self.clip(1.017,2,speed=1.5)])[0];data=probe(fractional);v=next(s for s in data['streams'] if s['codec_type']=='video')
  self.assertEqual(int(v['nb_frames']),51);self.assertAlmostEqual(float(v['start_time']),0,delta=.001);self.assertAlmostEqual(float(data['format']['duration']),1.7,delta=.001)
 def test_speed_extremes_and_silent_only(self):
  for speed in [.25,4]:
   result=self.output([self.clip(1,2,speed=speed)])[0];self.assertAlmostEqual(float(probe(result)['format']['duration']),1/speed,delta=.04)
  result=self.output([self.clip(0,1,fileId=self.other['id'])],files=[self.other])[0];self.assertLess(self.rms(self.audio(result),.2,.8),.0001)
 def test_validation_rejects_invalid_ranges_and_source_references(self):
  for clip in [self.clip(4,2),self.clip(speed=float('nan')),self.clip(end=7),self.clip(audio='bad'),self.clip(volume=201,audio='custom'),self.clip(fileId='no'),self.clip(crop=dict(x=.9,y=0,w=.5,h=1)),self.clip(crop=dict(x=0,y=0,w=.001,h=1))]:
   with self.subTest(clip=clip),self.assertRaises(ConversionError):video.plan([self.file],{'clips':[clip]})
  for opts in [{'clips':[]},{'clips':[self.clip()]*65},{'clips':[self.clip()],'mode':'bad'}]:
   with self.assertRaises(ConversionError):video.plan([self.file],opts)
 def test_rotation_and_model_match(self):
  rotated=self.root/'rotated.mp4';command([registry.FFMPEG,'-v','error','-display_rotation','90','-i',self.source,'-c','copy','-y',rotated],30)
  meta=inspect_file(rotated,rotated.name)|dict(id='c'*32,path=str(rotated));self.assertEqual((meta['width'],meta['height']),(180,320))
  result=self.output([self.clip(0,1,fileId=meta['id'])],files=[meta])[0];v=next(s for s in probe(result)['streams'] if s['codec_type']=='video');self.assertEqual((v['width'],v['height']),(180,320))
 def test_anamorphic_rotated_video_uses_display_dimensions_for_crop_and_preview(self):
  wide=self.root/'anamorphic.mp4';rotated=self.root/'anamorphic-rotated.mp4'
  command([registry.FFMPEG,'-v','error','-i',self.source,'-vf','setsar=2','-c:v','libx264','-preset','ultrafast','-c:a','copy','-y',wide],30)
  command([registry.FFMPEG,'-v','error','-display_rotation','90','-i',wide,'-c','copy','-y',rotated],30)
  meta=inspect_file(rotated,rotated.name)|dict(id='d'*32,path=str(rotated));self.assertEqual((meta['width'],meta['height']),(180,640))
  result=self.output([self.clip(0,1,fileId=meta['id'],crop=dict(x=0,y=.25,w=1,h=.5))],files=[meta])[0];v=next(s for s in probe(result)['streams'] if s['codec_type']=='video');self.assertEqual((v['width'],v['height']),(180,320))
  folder=self.root/'proxy';folder.mkdir();video.prepare(meta,folder);v=next(s for s in probe(folder/'video-preview.mp4')['streams'] if s['codec_type']=='video');self.assertEqual((v['width'],v['height']),(180,640));self.assertEqual(v['sample_aspect_ratio'],'1:1')
 def test_timeline_model(self):
  node=(__import__('shutil').which('node') or str(Path('runtime/node/bin/node.exe').resolve()))
  script="""const assert=require('node:assert/strict'),m=require('./public/video-model.js');let c={id:'x',fileId:'a',start:1,end:7,speed:2,audio:'custom',volume:25,crop:{x:0,y:0,w:1,h:1}};assert.equal(m.duration(c),3);let s=m.split([c],1,'y');assert.equal(s.clips[0].end,3);assert.equal(s.clips[1].start,3);assert.equal(s.clips[1].volume,25);assert.equal(m.total(s.clips),3);assert.equal(m.locate(s.clips,1).index,1);assert.equal(m.split([c],0,'z'),null);assert.equal(m.parseTime('01:02.5'),62.5);assert.ok(Number.isNaN(m.parseTime('00:65')));assert.ok(Number.isNaN(m.parseTime('x')));assert.deepEqual(m.cropPixels({x:.25,y:0,w:.5,h:1},320,180),{x:80,y:0,w:160,h:180});assert.deepEqual(m.targetSize(7680,4320),{width:3840,height:2160});"""
  subprocess.run([str(node),'-e',script],cwd=registry.ROOT,check=True,timeout=10,creationflags=subprocess.CREATE_NO_WINDOW)
