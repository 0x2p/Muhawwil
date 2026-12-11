/* One renderer for the crop preview and full-resolution image export. */
(function(root){
 'use strict';
 const clamp=(value,min,max)=>Math.min(max,Math.max(min,value));
 const ratios={'1:1':1,'4:3':4/3,'3:2':3/2,'16:9':16/9,'9:16':9/16,'4:5':4/5};
 function ratioValue(key,width,height){return key==='original'?width/height:ratios[key]||null;}
 function validate(state){
  const {width,height}=state.output,c=state.crop;
  if(!Number.isInteger(width)||!Number.isInteger(height)||Math.min(width,height)<1||Math.max(width,height)>8192||width*height>40000000)throw new Error('أبعاد الصورة أكبر من الحد المسموح.');
  if(!c||![c.x,c.y,c.w,c.h].every(Number.isFinite)||c.x<0||c.y<0||c.w<=0||c.h<=0||c.x+c.w>1.000001||c.y+c.h>1.000001)throw new Error('منطقة القص خارج حدود الصورة.');
 }
 function cropForRatio(width,height,key,current={x:0,y:0,w:1,h:1}){
  const ratio=ratioValue(key,width,height);if(!ratio)return {...current};
  const norm=ratio*height/width,w=Math.min(1,norm),h=Math.min(1,1/norm),cx=current.x+current.w/2,cy=current.y+current.h/2;
  return {x:clamp(cx-w/2,0,1-w),y:clamp(cy-h/2,0,1-h),w,h};
 }
 function outputForCrop(width,height,crop){
  width=Math.max(1,Math.round(width*crop.w));height=Math.max(1,Math.round(height*crop.h));const fit=Math.min(1,8192/Math.max(width,height),Math.sqrt(40000000/(width*height)));
  return {width:Math.max(1,Math.floor(width*fit)),height:Math.max(1,Math.floor(height*fit))};
 }
 function cropFromDrag(start,end,key,width,height){
  start={x:clamp(start.x,0,1),y:clamp(start.y,0,1)};end={x:clamp(end.x,0,1),y:clamp(end.y,0,1)};
  const dx=end.x-start.x,dy=end.y-start.y;let w=Math.abs(dx),h=Math.abs(dy),dirX=dx<0?-1:1,dirY=dy<0?-1:1,ratio=ratioValue(key,width,height);
  if(ratio){
   const normalized=ratio*height/width;
   if(w>h*normalized)h=w/normalized;else w=h*normalized;
   const factor=Math.min(1,w?(dirX>0?1-start.x:start.x)/w:1,h?(dirY>0?1-start.y:start.y)/h:1);w*=factor;h*=factor;
  }
  if(w*width<2||h*height<2)return null;
  return {x:Math.max(0,dirX>0?start.x:start.x-w),y:Math.max(0,dirY>0?start.y:start.y-h),w,h};
 }
 function moveCrop(crop,dx,dy){return {...crop,x:clamp(crop.x+dx,0,Math.max(0,1-crop.w)),y:clamp(crop.y+dy,0,Math.max(0,1-crop.h))};}
 function hitCrop(crop,point,displayWidth,displayHeight){
  const corners=[['nw',crop.x,crop.y],['ne',crop.x+crop.w,crop.y],['se',crop.x+crop.w,crop.y+crop.h],['sw',crop.x,crop.y+crop.h]];
  for(const [corner,x,y] of corners)if(Math.hypot((point.x-x)*displayWidth,(point.y-y)*displayHeight)<=12)return corner;
  return (crop.w<.999||crop.h<.999)&&point.x>crop.x&&point.x<crop.x+crop.w&&point.y>crop.y&&point.y<crop.y+crop.h?'move':'draw';
 }
 function layout(state,photoWidth,photoHeight,limit=Infinity){
  validate(state);const scale=Math.min(1,limit/Math.max(state.output.width,state.output.height)),c=state.crop;
  return {width:Math.max(1,Math.round(state.output.width*scale)),height:Math.max(1,Math.round(state.output.height*scale)),scale,sx:c.x*photoWidth,sy:c.y*photoHeight,sw:c.w*photoWidth,sh:c.h*photoHeight};
 }
 function adjustPixels(data,width,height,settings){
  const light=2**clamp(settings.exposure,-1,1),contrast=clamp(settings.contrast,75,125)/100,saturation=clamp(settings.saturation,50,150)/100;
  for(let i=0;i<data.length;i+=4){
   let r=(data[i]*light-127.5)*contrast+127.5,g=(data[i+1]*light-127.5)*contrast+127.5,b=(data[i+2]*light-127.5)*contrast+127.5;
   const gray=.2126*r+.7152*g+.0722*b;data[i]=clamp(gray+(r-gray)*saturation,0,255);data[i+1]=clamp(gray+(g-gray)*saturation,0,255);data[i+2]=clamp(gray+(b-gray)*saturation,0,255);
  }
  return data;
 }
 function render(canvas,photo,state,{limit=Infinity,createCanvas,cropPreview=false,cache=null}={}){
  const sourceWidth=photo.naturalWidth||photo.width,sourceHeight=photo.naturalHeight||photo.height;
  const view=cropPreview?{...state,crop:{x:0,y:0,w:1,h:1},output:outputForCrop(sourceWidth,sourceHeight,{x:0,y:0,w:1,h:1})}:state;
  const m=layout(view,sourceWidth,sourceHeight,limit);canvas.width=m.width;canvas.height=m.height;const ctx=canvas.getContext('2d');
  const key=JSON.stringify([m.sx,m.sy,m.sw,m.sh,m.width,m.height,state.adjustments]);let pixels=cache?.key===key?cache.canvas:null;
  if(!pixels){
   pixels=createCanvas(m.width,m.height);const context=pixels.getContext('2d',{willReadFrequently:true});context.drawImage(photo,m.sx,m.sy,m.sw,m.sh,0,0,m.width,m.height);const data=context.getImageData(0,0,m.width,m.height);adjustPixels(data.data,m.width,m.height,state.adjustments);context.putImageData(data,0,0);if(cache){cache.key=key;cache.canvas=pixels;}
  }
  if(state.format==='jpg'){ctx.fillStyle='#fff';ctx.fillRect(0,0,m.width,m.height);}ctx.drawImage(pixels,0,0);
  if(cropPreview){
   const c=state.crop,x=c.x*m.width,y=c.y*m.height,w=c.w*m.width,h=c.h*m.height;ctx.fillStyle='#0007';ctx.beginPath();ctx.rect(0,0,m.width,m.height);ctx.rect(x,y,w,h);ctx.fill('evenodd');ctx.strokeStyle='#fff';ctx.lineWidth=2;ctx.strokeRect(x,y,w,h);
   ctx.lineWidth=1;ctx.strokeStyle='#ffffff70';ctx.beginPath();for(let i=1;i<3;i++){ctx.moveTo(x+w*i/3,y);ctx.lineTo(x+w*i/3,y+h);ctx.moveTo(x,y+h*i/3);ctx.lineTo(x+w,y+h*i/3);}ctx.stroke();ctx.fillStyle='#fff';ctx.strokeStyle='#5b3ee4';
   for(const [hx,hy] of [[x,y],[x+w,y],[x+w,y+h],[x,y+h]]){ctx.fillRect(hx-6,hy-6,12,12);ctx.strokeRect(hx-6,hy-6,12,12);}
  }
  return m;
 }
 const api={clamp,ratios,ratioValue,cropForRatio,cropFromDrag,moveCrop,hitCrop,outputForCrop,validate,layout,adjustPixels,render};if(typeof module!=='undefined'&&module.exports)module.exports=api;else root.ImageRenderer=api;
})(typeof self!=='undefined'?self:globalThis);
