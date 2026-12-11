'use strict';
const {gsap}=require('../public/vendor/gsap.min.js');
const readline=require('node:readline');
const motion=require('./wheel_motion.json');
let states=[],generation=0,dirty=false,blocked=false,openingTimeline;
const opening={scale:1,rotation:0};
const noticeMotion=require('./notice_motion.json');
const notice={opacity:0,offset:noticeMotion.enterOffset};let noticeGeneration=0,noticeTimeline,noticeDone=true,noticePending=false;
function noticeFrame(){
 if(blocked){noticePending=true;return;}
 const ok=process.stdout.write(JSON.stringify({channel:'notice',generation:noticeGeneration,opacity:notice.opacity,offset:notice.offset,done:noticeDone})+'\n');
 if(!ok)blocked=true;noticePending=false;
}
function frame(){if(blocked){dirty=true;return;}const ok=process.stdout.write(JSON.stringify({generation,weights:states.map(s=>s.weight),opening:{scale:opening.scale,rotation:opening.rotation}})+'\n');if(!ok)blocked=true;dirty=false;}
process.stdout.on('drain',()=>{blocked=false;if(dirty)frame();if(noticePending)noticeFrame();});
readline.createInterface({input:process.stdin}).on('line',line=>{try{
 const message=JSON.parse(line);
 if(message.notice){
  noticeGeneration=message.generation;noticeTimeline?.kill();noticeDone=false;
  if(message.reset)gsap.set(notice,{opacity:0,offset:message.reduced?0:noticeMotion.enterOffset});
  const target={opacity:message.visible?1:0,offset:message.reduced?0:message.visible?0:noticeMotion.exitOffset};
  if(message.reduced){gsap.set(notice,target);noticeDone=true;noticeFrame();}
  else{
   noticeTimeline=gsap.timeline({onUpdate:noticeFrame,onComplete:()=>{noticeDone=true;noticeFrame();}});
   noticeTimeline.to(notice,{...target,duration:message.visible?noticeMotion.enterDuration:noticeMotion.exitDuration,ease:message.visible?'power3.out':'power2.inOut'},0);noticeFrame();
  }
  return;
 }
 if(!Number.isInteger(message.count)||message.count<0||message.count>32)return;
 generation=message.generation;
 if(message.reset||states.length!==message.count){gsap.killTweensOf(states);states=Array.from({length:message.count},()=>({weight:0}));openingTimeline?.kill();gsap.set(opening,{scale:1,rotation:0});}
 if(message.open){
  openingTimeline?.kill();
  if(message.reduced)gsap.set(opening,{scale:1,rotation:0});
  else{
   gsap.set(opening,{scale:motion.openScale,rotation:motion.openRotation});
   openingTimeline=gsap.timeline({defaults:{duration:motion.openDuration,ease:motion.openEase},onUpdate:frame,onComplete:frame});
   openingTimeline.to(opening,{scale:1,rotation:0},0);
  }
 }else if(message.reduced){openingTimeline?.kill();gsap.set(opening,{scale:1,rotation:0});}
 const target=Number.isInteger(message.index)?message.index:-1;
 gsap.to(states,{weight:i=>i===target?1:0,duration:message.reduced?0:motion.hoverDuration,ease:motion.hoverEase,overwrite:true,onUpdate:frame,onComplete:frame});
 frame();
}catch(error){process.stderr.write('Invalid animation message\n');}}).on('close',()=>{gsap.globalTimeline.clear();gsap.ticker.sleep();process.exit(0);});
