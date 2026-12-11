/* Shared, frame-aligned timeline arithmetic. Time fields use source seconds. */
(function(root){
 'use strict';
 const FPS=30,clamp=(v,a,b)=>Math.max(a,Math.min(b,v)),copy=v=>JSON.parse(JSON.stringify(v));
 function duration(clip){return Math.max(1,Math.round((clip.end-clip.start)/clip.speed*FPS))/FPS;}
 function total(clips){return clips.reduce((sum,clip)=>sum+duration(clip),0);}
 function frameTime(clips,time){return clamp(Math.round(time*FPS)/FPS,0,total(clips));}
 function timelineLayout(clips,viewport){
  const length=total(clips),gap=6,padding=12,available=Math.max(0,viewport-padding*2-gap*Math.max(0,clips.length-1));let left=padding,start=0;
  const items=clips.map(clip=>{const span=duration(clip),width=Math.max(112,length?available*span/length:0),item={left,width,start,duration:span};left+=width+gap;start+=span;return item;});return {items,width:Math.max(viewport,left-(clips.length?gap:0)+padding)};
 }
 function timelineTime(layout,x){for(const item of layout.items){if(x<=item.left)return item.start;if(x<=item.left+item.width)return item.start+clamp((x-item.left)/item.width,0,1)*item.duration;}const last=layout.items.at(-1);return last?last.start+last.duration:0;}
 function timelineX(layout,time){for(let i=0;i<layout.items.length;i++){const item=layout.items[i];if(time<item.start+item.duration-1e-7||i===layout.items.length-1)return item.left+clamp((time-item.start)/item.duration,0,1)*item.width;}return 12;}
 function locate(clips,time){let offset=0;for(let index=0;index<clips.length;index++){const clip=clips[index],d=duration(clip);if(time<offset+d-1e-7||index===clips.length-1)return {index,offset,local:clamp(time-offset,0,d),source:clamp(clip.start+(time-offset)*clip.speed,clip.start,clip.end)};offset+=d;}return null;}
 function canSplit(clips,time){const at=locate(clips,time);if(!at)return false;const clip=clips[at.index],cut=clip.start+Math.round(at.local*FPS)/FPS*clip.speed,min=clip.speed/FPS;return cut-clip.start>=min-1e-7&&clip.end-cut>=min-1e-7;}
 function split(clips,time,id){if(!canSplit(clips,time))return null;const at=locate(clips,time),clip=clips[at.index],cut=clip.start+Math.round(at.local*FPS)/FPS*clip.speed,next=copy(clips);next.splice(at.index,1,{...copy(clip),end:cut},{...copy(clip),id,start:cut});return {clips:next,index:at.index+1};}
 function parseTime(text){const parts=String(text).trim().split(':');if(!parts.length||parts.length>3||parts.some(p=>!/^\d+(?:\.\d+)?$/.test(p)))return NaN;if(parts.length>1&&parts.slice(1).some(p=>Number(p)>=60))return NaN;return parts.reduce((sum,p)=>sum*60+Number(p),0);}
 function formatTime(time){time=Math.max(0,Math.round(time*1000));const min=Math.floor(time/60000),seconds=Math.floor(time/1000)%60;return String(min).padStart(2,'0')+':'+String(seconds).padStart(2,'0')+'.'+String(time%1000).padStart(3,'0');}
 function cropPixels(c,width,height){const w=Math.min(width,Math.max(2,Math.floor(width*c.w/2)*2)),h=Math.min(height,Math.max(2,Math.floor(height*c.h/2)*2));return {x:Math.min(width-w,Math.floor(width*c.x/2)*2),y:Math.min(height-h,Math.floor(height*c.y/2)*2),w,h};}
 function targetSize(w,h){const scale=Math.min(1,3840/Math.max(w,h),Math.sqrt(8294400/(w*h)));return {width:Math.max(2,Math.floor(w*scale/2)*2),height:Math.max(2,Math.floor(h*scale/2)*2)};}
 const api={FPS,clamp,copy,duration,total,frameTime,timelineLayout,timelineTime,timelineX,locate,canSplit,split,parseTime,formatTime,cropPixels,targetSize};if(typeof module!=='undefined'&&module.exports)module.exports=api;else root.VideoModel=api;
})(typeof self!=='undefined'?self:globalThis);
