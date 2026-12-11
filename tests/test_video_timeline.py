import subprocess,unittest
from pathlib import Path
from app import registry

class VideoTimelineTests(unittest.TestCase):
 def test_click_drag_mapping_remains_exact_across_trim_speed_gaps_and_scroll(self):
  node=(__import__('shutil').which('node') or str(Path('runtime/node/bin/node.exe').resolve()))
  script=r"""
const assert=require('node:assert/strict'),M=require('./public/video-model.js');
const clips=[{id:'a',fileId:'x',start:2,end:8,speed:2,audio:'normal',volume:100,crop:{x:0,y:0,w:1,h:1}},{id:'b',fileId:'x',start:8,end:12,speed:.5,audio:'mute',volume:100,crop:{x:0,y:0,w:1,h:1}}];
const layout=M.timelineLayout(clips,720);
assert.equal(layout.items.length,2);assert.ok(layout.width>=720);
assert.equal(layout.items[0].start,0);assert.equal(layout.items[1].start,3);
assert.equal(M.timelineTime(layout,-500),0);assert.equal(M.timelineTime(layout,10000),11);
assert.equal(M.timelineTime(layout,layout.items[1].left-3),3);
assert.equal(M.frameTime(clips,-50),0);assert.equal(M.frameTime(clips,500),11);
for(let frame=0;frame<=330;frame++){
 const t=frame/30,x=M.timelineX(layout,t),mapped=M.timelineTime(layout,x);
 assert.ok(Math.abs(t-mapped)<1e-6);assert.ok(Math.abs(M.frameTime(clips,mapped)-t)<1e-6);
 const at=M.locate(clips,t);assert.ok(at.source>=clips[at.index].start&&at.source<=clips[at.index].end);
}
const target=M.timelineTime(layout,layout.items[1].left+layout.items[1].width/2),split=M.split(clips,M.frameTime(clips,target),'c');
assert.equal(split.clips.length,3);assert.equal(M.total(split.clips),11);assert.equal(split.clips[1].audio,'mute');assert.equal(split.clips[2].audio,'mute');assert.equal(split.clips[0].audio,'normal');assert.equal(split.clips[2].start,10);
const short=clips[0];const lots=Array.from({length:64},(_,i)=>({...short,id:String(i),end:i===0?2+2/30:8}));
const overflow=M.timelineLayout(lots,500);assert.ok(overflow.width>500);assert.ok(overflow.width<10000);
for(const item of overflow.items){assert.ok(item.width>=112);assert.ok(Math.abs(M.timelineTime(overflow,item.left+item.width*.5)-(item.start+item.duration*.5))<1e-6);}
assert.equal(M.timelineLayout([],720).width,720);assert.equal(M.timelineTime(M.timelineLayout([],720),200),0);assert.equal(M.timelineX(M.timelineLayout([],720),5),12);
const one=M.timelineLayout([short],720);assert.equal(one.items[0].width,696);
"""
  subprocess.run([str(node),'-e',script],cwd=registry.ROOT,check=True,timeout=10,creationflags=subprocess.CREATE_NO_WINDOW)
