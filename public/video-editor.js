'use strict';
(()=>{
 const q=id=>document.getElementById(id),M=VideoModel,R=ImageRenderer,clone=M.copy,media=q('videoSource'),canvas=q('videoCanvas'),stage=q('videoStage'),timeline=q('videoTimeline');
 const sources=new Map(),previews=new Map(),thumbs=new Map();let thumbnailQueue=Promise.resolve(),thumbnailClosed=false,clips=[],selected=-1,undo=[],redo=[],position=0,busy=false,loading=false,previewing=0,quietPreview=false,generation=0,playing=false,raf=0,cropping=false,draft=null,ratio='free',drag=null,trimDrag=null,scrub=null,trackLayout=M.timelineLayout([],0),audioContext=null,gainNode=null,volumeBefore=null;
 const current=()=>clips[selected],offset=index=>M.total(clips.slice(0,index)),snapshot=()=>({clips:clone(clips),selected,position}),uid=()=>crypto.randomUUID();
 function message(text,error=false){q('videoStatus').textContent=text;q('videoStatus').classList.toggle('error',error);}
 function remember(before){if(JSON.stringify(before.clips)===JSON.stringify(clips))return;undo.push(before);if(undo.length>40)undo.shift();redo=[];}
 function pause(){playing=false;media.pause();cancelAnimationFrame(raf);raf=0;q('videoPlay').innerHTML=icon('triangle');q('videoPlay').setAttribute('aria-label',translateUI('تشغيل'));}
 function state(){
  document.body.dataset.videoInUse=String(Boolean(clips.length || loading || busy));
  const blocked=busy||loading||previewing>0,ready=!!current()&&!blocked,tools=!!config?.tools.some(t=>t.id==='video_edit');
  q('videoInput').disabled=blocked||!tools;q('videoFields').disabled=!ready;q('videoSave').disabled=!ready||cropping;q('videoSaveParts').disabled=!ready||cropping;q('videoSaveParts').hidden=clips.length<2;
  q('videoUndo').disabled=blocked||!undo.length;q('videoRedo').disabled=blocked||!redo.length;q('videoClear').disabled=blocked||!clips.length;
  q('videoPlay').disabled=!ready||cropping||!!scrub;q('videoSeek').disabled=!ready||cropping;q('videoSplit').disabled=!ready||cropping||!!scrub||clips.length>=64||!M.canSplit(clips,position);
  q('videoEarlier').disabled=!ready||cropping||selected<=0;q('videoLater').disabled=!ready||cropping||selected>=clips.length-1;q('videoRemove').disabled=!ready||cropping;
  q('videoLoading').hidden=!previewing||quietPreview;q('videoCropActions').hidden=!cropping;q('videoCrop').setAttribute('aria-pressed',String(cropping));
  for(const id of ['videoApplyCrop','videoCancelCrop','videoCropRatio'])q(id).disabled=blocked;
  q('videoAudio').disabled=!ready||!sources.get(current()?.fileId)?.hasAudio;
  timeline.querySelectorAll('button:not(#videoSplit)').forEach(b=>b.disabled=blocked||cropping);
  q('videoPlayheadHandle').setAttribute('aria-disabled',String(blocked||cropping));
  q('videoSplit').hidden=!clips.length||cropping;
 }
 function sync(rebuild=true){
  const clip=current(),source=sources.get(clip?.fileId);q('videoFileName').textContent=source?.name||'';
  q('videoSelection').textContent=clip?(translateUI("اللقطة ") + String(selected+1) + translateUI(" من ") + String(clips.length) + ""):translateUI('اختر لقطة للتعديل.');
  q('videoStart').value=M.formatTime(clip?.start||0);q('videoEnd').value=M.formatTime(clip?.end||0);q('videoSpeed').value=clip?.speed||1;
  q('videoSourceDuration').textContent=source?translateUI('مدة الأصل ')+M.formatTime(source.duration):'';q('videoAudio').value=clip?.audio||'normal';q('videoVolume').value=clip?.volume??100;volumeLabel();
  q('videoVolumeControl').hidden=clip?.audio!=='custom';q('videoAudioNote').textContent=source&&!source.hasAudio?translateUI('هذه اللقطة بدون صوت.'):translateUI('عدّل صوت هذه اللقطة فقط.');
  if(source&&clip){const c=M.cropPixels(clip.crop,source.width,source.height),out=M.targetSize(c.w,c.h);q('videoDimensions').textContent=out.width+' × '+out.height+' px';}else q('videoDimensions').textContent='';
  document.body.dataset.videoInUse=String(Boolean(clips.length || loading || busy));
  q('videoCropRatio').value=ratio;q('videoEmpty').hidden=!!clips.length;canvas.hidden=!clips.length;if(rebuild)renderTimeline();updatePosition();state();draw();
 }
 function volumeLabel(){const value=Number(q('videoVolume').value);q('videoVolumeValue').value=value+'%';q('videoVolume').style.setProperty('--editor-range-fill',(value/2)+'%');}
 function renderTimeline(){
  const lane=q('videoClipLane'),ruler=q('videoRuler');lane.replaceChildren();ruler.replaceChildren();trackLayout=M.timelineLayout(clips,timeline.clientWidth);q('videoTimelineTrack').style.width=trackLayout.width+'px';q('videoPlayhead').hidden=!clips.length;
  if(!clips.length){lane.append(node('p',translateUI('أضف فيديو لبدء القص.'),'video-timeline-empty'));return;}
  clips.forEach((clip,index)=>{
   const source=sources.get(clip.fileId),item=trackLayout.items[index],card=node('div',undefined,'video-clip'+(index===selected?' selected':''));card.dataset.index=index;card.style.width=item.width+'px';
   const film=node('div',undefined,'video-filmstrip');film.setAttribute('aria-hidden','true');card.append(film);paintFilm(film,clip,item.width);
   const button=action('',event=>{if(event.detail!==0||busy||loading||previewing||cropping||scrub)return;void loadAt(offset(index),false);},'video-clip-body');button.setAttribute('aria-pressed',String(index===selected));button.setAttribute('aria-label',(translateUI("اللقطة ") + String(index+1) + ": " + String(source.name) + ""));
   const name=node('strong',source.name,'video-clip-name');name.dir='auto';const detail=node('span',undefined,'video-clip-detail'),audio=node('span');audio.innerHTML=icon(clip.audio==='mute'?'mute':'speaker');audio.title=clip.audio==='mute'?translateUI('مكتوم'):clip.audio==='custom'?clip.volume+'%':translateUI('عادي');detail.append(audio,node('span',clip.audio==='custom'?clip.volume+'%':clip.audio==='mute'?translateUI('مكتوم'):translateUI('عادي')),node('b',M.duration(clip).toFixed(2)+' s · '+clip.speed+'×'));button.append(name,detail);card.append(button);
   for(const edge of ['start','end']){const handle=node('button',undefined,'video-trim '+edge);handle.type='button';handle.dataset.edge=edge;handle.setAttribute('aria-label',edge==='start'?translateUI('بداية اللقطة؛ استخدم الأسهم للقص'):translateUI('نهاية اللقطة؛ استخدم الأسهم للقص'));card.append(handle);}lane.append(card);
   const steps=Math.max(1,Math.floor(item.width/100));for(let i=0;i<steps;i++){const mark=node('span',M.formatTime(item.start+item.duration*i/steps).slice(0,-4),'video-ruler-mark');mark.style.left=(item.left+item.width*i/steps)+'px';ruler.append(mark);}
  });
  const last=trackLayout.items.at(-1),end=node('span',M.formatTime(M.total(clips)).slice(0,-4),'video-ruler-mark end');end.style.left=(last.left+last.width)+'px';ruler.append(end);
 }
 function paintFilm(film,clip,width){
  film.replaceChildren();const frames=thumbs.get(clip.fileId)?.frames;if(!frames?.length)return;
  const count=Math.max(2,Math.min(12,Math.ceil(width/76)));for(let i=0;i<count;i++){const time=clip.start+(clip.end-clip.start)*(i+.5)/count,frame=frames.reduce((best,f)=>Math.abs(f.time-time)<Math.abs(best.time-time)?f:best),image=document.createElement('img');image.alt='';image.draggable=false;image.src=frame.url;film.append(image);}
 }
 function mediaEvent(video,event,ready){if(ready())return Promise.resolve();return new Promise((resolve,reject)=>{const finish=error=>{clearTimeout(timer);video.removeEventListener(event,ok);video.removeEventListener('error',bad);error?reject(error):resolve();},ok=()=>finish(),bad=()=>finish(new Error('thumbnail')),timer=setTimeout(bad,10000);video.addEventListener(event,ok,{once:true});video.addEventListener('error',bad,{once:true});});}
 function thumbnails(fid,url){
  if(thumbs.has(fid)||thumbnailClosed)return;const entry={frames:[]};thumbs.set(fid,entry);
  thumbnailQueue=thumbnailQueue.catch(()=>{}).then(async()=>{
   if(thumbnailClosed)return;const video=document.createElement('video');video.muted=true;video.preload='auto';video.playsInline=true;video.hidden=true;stage.append(video);
   try{video.src=url;video.load();await mediaEvent(video,'loadedmetadata',()=>video.readyState>=1);const image=document.createElement('canvas'),fit=144/Math.max(video.videoWidth,video.videoHeight);image.width=Math.max(2,Math.round(video.videoWidth*fit));image.height=Math.max(2,Math.round(video.videoHeight*fit));
    for(let i=0;i<6&&!thumbnailClosed;i++){const time=Math.min(Math.max(.001,(i+.5)/6*video.duration),video.duration-.001);video.currentTime=time;await mediaEvent(video,'seeked',()=>!video.seeking&&Math.abs(video.currentTime-time)<.02);await mediaEvent(video,'canplay',()=>video.readyState>=2);image.getContext('2d').drawImage(video,0,0,image.width,image.height);const blob=await new Promise(resolve=>image.toBlob(resolve,'image/jpeg',.7));if(blob&&!thumbnailClosed)entry.frames.push({time,url:URL.createObjectURL(blob)});}
    if(!thumbnailClosed)q('videoClipLane').querySelectorAll('.video-clip').forEach(card=>{const clip=clips[Number(card.dataset.index)];if(clip?.fileId===fid)paintFilm(card.querySelector('.video-filmstrip'),clip,card.clientWidth);});
   }catch{}finally{video.removeAttribute('src');video.load();video.remove();}
  });
 }
 function updatePosition(){
  const total=M.total(clips);position=M.clamp(position,0,total);q('videoTime').value=M.formatTime(position)+' / '+M.formatTime(total);q('videoSeek').max=Math.max(.001,total);q('videoSeek').value=position;
  const x=M.timelineX(trackLayout,position);q('videoPlayhead').style.transform=`translateX(${x}px)`;q('videoCutTime').value=M.formatTime(position);q('videoPlayheadHandle').setAttribute('aria-valuenow',String(position));q('videoPlayheadHandle').setAttribute('aria-valuemax',String(total));q('videoPlayheadHandle').setAttribute('aria-valuetext',M.formatTime(position));
  q('videoPlayhead').classList.toggle('near-start',x<80);q('videoPlayhead').classList.toggle('near-end',x>trackLayout.width-80);
  q('videoClipLane').querySelectorAll('.video-clip').forEach((el,index)=>{el.classList.toggle('selected',index===selected);el.querySelector('.video-clip-body').setAttribute('aria-pressed',String(index===selected));});
  q('videoSplit').disabled=busy||loading||!!previewing||cropping||!!scrub||clips.length>=64||!M.canSplit(clips,position);
 }
 function draw(){
  if(!current()||media.readyState<2||!media.videoWidth||media.dataset.fileId!==current().fileId)return;
  const clip=current(),source=sources.get(clip.fileId),context=canvas.getContext('2d');
  let out,crop;if(cropping){out={width:source.width,height:source.height};crop={x:0,y:0,w:source.width,h:source.height};}else{const first=sources.get(clips[0].fileId),main=M.cropPixels(clips[0].crop,first.width,first.height);out=M.targetSize(main.w,main.h);crop=M.cropPixels(clip.crop,source.width,source.height);}
  const scale=Math.min(1,960/Math.max(out.width,out.height)),w=Math.max(2,Math.round(out.width*scale)),h=Math.max(2,Math.round(out.height*scale));if(canvas.width!==w||canvas.height!==h){canvas.width=w;canvas.height=h;}
  context.fillStyle='#000';context.fillRect(0,0,w,h);const sw=crop.w/source.width*media.videoWidth,sh=crop.h/source.height*media.videoHeight,fit=Math.min(w/sw,h/sh),dw=sw*fit,dh=sh*fit;
  context.drawImage(media,crop.x/source.width*media.videoWidth,crop.y/source.height*media.videoHeight,sw,sh,(w-dw)/2,(h-dh)/2,dw,dh);
  if(cropping&&draft){const x=draft.x*w,y=draft.y*h,cw=draft.w*w,ch=draft.h*h;context.fillStyle='#0008';context.beginPath();context.rect(0,0,w,h);context.rect(x,y,cw,ch);context.fill('evenodd');context.strokeStyle='#fff';context.lineWidth=2;context.strokeRect(x,y,cw,ch);context.lineWidth=1;context.strokeStyle='#ffffff70';context.beginPath();for(let i=1;i<3;i++){context.moveTo(x+cw*i/3,y);context.lineTo(x+cw*i/3,y+ch);context.moveTo(x,y+ch*i/3);context.lineTo(x+cw,y+ch*i/3);}context.stroke();for(const [cx,cy] of [[x,y],[x+cw,y],[x+cw,y+ch],[x,y+ch]]){context.fillStyle='#fff';context.fillRect(cx-5,cy-5,10,10);}}
 }
 function audioSettings(){const c=current();if(!c)return;media.playbackRate=c.speed;media.preservesPitch=true;const gain=c.audio==='mute'?0:c.audio==='custom'?c.volume/100:1;if(gainNode)gainNode.gain.setValueAtTime(gain,audioContext.currentTime);else media.volume=Math.min(1,gain);}
 async function enableAudio(){
  if(!audioContext){const Audio=window.AudioContext||window.webkitAudioContext;if(!Audio)return;audioContext=new Audio();const source=audioContext.createMediaElementSource(media);gainNode=audioContext.createGain();source.connect(gainNode);gainNode.connect(audioContext.destination);media.volume=1;}
  await audioContext.resume();audioSettings();
 }
 function waitMedia(event,check){if(check())return Promise.resolve();return new Promise((resolve,reject)=>{const finish=error=>{clearTimeout(timer);media.removeEventListener(event,ok);media.removeEventListener('error',bad);error?reject(error):resolve();},ok=()=>finish(),bad=()=>finish(new Error(translateUI('تعذّر تشغيل المعاينة. جرّب إضافة الفيديو مرة ثانية.'))),timer=setTimeout(()=>finish(new Error(translateUI('استغرق فتح المعاينة وقتًا طويلًا. حاول مرة ثانية.'))),20000);media.addEventListener(event,ok,{once:true});media.addEventListener('error',bad,{once:true});});}
 async function preview(fid){if(previews.has(fid))return previews.get(fid);const result=await api('/api/video-preview',{id:fid});previews.set(fid,result);return result;}
 async function loadAt(time,autoplay=false){
  if(!clips.length)return;const ticket=++generation;pause();cropping=false;draft=null;drag=null;const at=M.locate(clips,time);selected=at.index;position=M.clamp(time,0,M.total(clips));quietPreview=media.dataset.fileId===current().fileId&&media.readyState>=1;previewing++;uploading++;updateButton();sync();
  try{
   const clip=current(),result=await preview(clip.fileId);if(ticket!==generation)return;
   if(media.getAttribute('src')!==result.url){media.dataset.fileId='';media.src=result.url;media.load();await waitMedia('loadedmetadata',()=>media.readyState>=1);if(ticket!==generation)return;}media.dataset.fileId=clip.fileId;
   const target=Math.min(Math.max(.001,at.source),Math.max(0,(media.duration||sources.get(clip.fileId).duration)-.001));if(Math.abs(media.currentTime-target)>.0001)media.currentTime=target;
   await waitMedia('seeked',()=>!media.seeking&&Math.abs(media.currentTime-target)<.02);
   await waitMedia('canplay',()=>media.readyState>=2);if(ticket!==generation)return;audioSettings();draw();thumbnails(clip.fileId,result.url);if(media.requestVideoFrameCallback)media.requestVideoFrameCallback(()=>{if(ticket===generation)draw();});if(autoplay)await play();
  }catch(error){if(ticket===generation){pause();message(error.message,true);}}
  finally{previewing--;uploading--;updateButton();state();}
 }
 async function play(){if(!current()||cropping)return;await enableAudio();audioSettings();await media.play();playing=true;q('videoPlay').innerHTML=icon('pause');q('videoPlay').setAttribute('aria-label',translateUI('إيقاف مؤقت'));cancelAnimationFrame(raf);raf=requestAnimationFrame(tick);}
 function tick(){
  raf=0;if(!playing||!current())return;const clip=current();position=offset(selected)+M.clamp((media.currentTime-clip.start)/clip.speed,0,M.duration(clip));updatePosition();draw();
  if(media.currentTime>=clip.end-.015||media.ended){if(selected<clips.length-1){void loadAt(offset(selected+1),true);return;}position=M.total(clips);pause();updatePosition();state();return;}raf=requestAnimationFrame(tick);
 }
 media.addEventListener('seeked',draw);media.addEventListener('loadeddata',draw);media.addEventListener('error',()=>{if(!previewing&&clips.length){pause();message(translateUI('تعذّر تشغيل المعاينة. أضف الفيديو مرة ثانية.'),true);}});
 q('videoPlay').addEventListener('click',()=>{if(playing)pause();else if(position>=M.total(clips)-.001)void loadAt(0,true);else play().catch(error=>message(error.message,true));});
 q('videoSeek').addEventListener('input',()=>{void loadAt(Number(q('videoSeek').value),false);});
 function seekDraft(time){
  if(!clips.length)return;position=M.frameTime(clips,time);const at=M.locate(clips,position),changed=selected!==at.index;selected=at.index;
  if(changed)sync(false);else updatePosition();
  if(media.dataset.fileId===current().fileId&&media.readyState>=2){audioSettings();media.currentTime=Math.min(Math.max(.001,at.source),Math.max(0,media.duration-.001));}
  else{const context=canvas.getContext('2d');context.fillStyle='#000';context.fillRect(0,0,canvas.width,canvas.height);}
 }
 function pointerTime(event){return M.timelineTime(trackLayout,event.clientX-q('videoTimelineTrack').getBoundingClientRect().left-(scrub?.grabOffset||0));}
 timeline.addEventListener('pointerdown',event=>{
  if(event.button!==0||!clips.length||busy||loading||previewing||cropping||event.target.closest('[data-edge],.video-cut-anchor'))return;
  event.preventDefault();pause();const grabOffset=event.target.closest('#videoPlayheadHandle')?event.clientX-q('videoTimelineTrack').getBoundingClientRect().left-M.timelineX(trackLayout,position):0;scrub={id:event.pointerId,before:position,grabOffset};timeline.classList.add('scrubbing');timeline.setPointerCapture(event.pointerId);q('videoPlayheadHandle').focus({preventScroll:true});seekDraft(pointerTime(event));state();
 });
 timeline.addEventListener('pointermove',event=>{if(!scrub||scrub.id!==event.pointerId)return;const bounds=timeline.getBoundingClientRect();if(event.clientX<bounds.left+18)timeline.scrollLeft-=12;else if(event.clientX>bounds.right-18)timeline.scrollLeft+=12;seekDraft(pointerTime(event));});
 function finishScrub(event,cancel=false){if(!scrub||scrub.id!==event.pointerId)return;const target=cancel?scrub.before:M.frameTime(clips,pointerTime(event));scrub=null;timeline.classList.remove('scrubbing');if(timeline.hasPointerCapture(event.pointerId))timeline.releasePointerCapture(event.pointerId);void loadAt(target);}
 timeline.addEventListener('pointerup',event=>finishScrub(event));timeline.addEventListener('pointercancel',event=>finishScrub(event,true));timeline.addEventListener('lostpointercapture',event=>{if(scrub)finishScrub(event,true);});
 timeline.addEventListener('keydown',event=>{
  if(event.target.closest('[data-edge]')||busy||loading||previewing||cropping||!clips.length)return;
  if(['ArrowLeft','ArrowRight','Home','End'].includes(event.key)){event.preventDefault();const next=event.key==='Home'?0:event.key==='End'?M.total(clips):position+(event.key==='ArrowLeft'?-1:1)*(event.shiftKey?10:1)/30;pause();seekDraft(next);const x=M.timelineX(trackLayout,position);if(x<timeline.scrollLeft+20||x>timeline.scrollLeft+timeline.clientWidth-20)timeline.scrollLeft=Math.max(0,x-timeline.clientWidth/2);void loadAt(position);}
  else if(event.code==='KeyS'&&!q('videoSplit').disabled){event.preventDefault();q('videoSplit').click();}
  else if(event.code==='Space'&&event.target.id==='videoPlayheadHandle'){event.preventDefault();q('videoPlay').click();}
 });
 async function addFiles(list){
  if(busy||loading||previewing||!list.length)return;if(!config?.tools.some(t=>t.id==='video_edit')){message(translateUI('محرك تحرير الفيديو غير جاهز.'),true);return;}
  if(clips.length+list.length>64||new Set(clips.map(c=>c.fileId)).size+list.length>30){message(translateUI('قلّل عدد الملفات أو اللقطات وحاول مرة ثانية.'),true);return;}
  pause();cropping=false;loading=true;uploading++;updateButton();state();message(translateUI('جارٍ قراءة الفيديو…'));const before=snapshot(),first=clips.length;let errors=[];
  try{
   for(const file of list){
    try{
     if(file.size>64*1048576)throw new Error(translateUI('حجم ')+file.name+translateUI(' أكبر من المسموح. قلّل حجمه وحاول مرة ثانية.'));
     const response=await fetch('/api/files',{method:'POST',headers:{'X-Muhawwil-Token':config.token,'X-Filename':encodeURIComponent(file.name),'Content-Type':'application/octet-stream'},body:file}),meta=await response.json();if(!response.ok)throw new Error(meta.error||translateUI('تعذّر قراءة الفيديو.'));
     if(!config.tools.find(t=>t.id==='video_edit').inputs.includes(meta.format)||!meta.hasVideo)throw new Error(translateUI('اختر فيديو مناسبًا للتحرير.'));
     if(!Number.isFinite(meta.duration)||meta.duration<=0||M.total(clips)+Math.round(meta.duration*30)/30>3600||[...new Set(clips.map(c=>c.fileId))].reduce((s,id)=>s+sources.get(id).size,0)+meta.size>256*1048576)throw new Error(translateUI('قلّل مدة المقاطع أو أحجامها وحاول مرة ثانية.'));
     sources.set(meta.id,meta);clips.push({id:uid(),fileId:meta.id,start:0,end:meta.duration,speed:1,audio:'normal',volume:100,crop:{x:0,y:0,w:1,h:1},ratio:'free'});
    }catch(error){errors.push(error.message);}
   }
   if(clips.length>first){selected=first;position=offset(first);remember(before);}sync();
  }finally{loading=false;uploading--;updateButton();state();}
  if(clips.length>first)await loadAt(position);message(errors.join(' ')||'');
 }
 q('videoInput').addEventListener('change',event=>{const list=[...event.target.files];event.target.value='';void addFiles(list);});
 for(const type of ['dragenter','dragover'])stage.addEventListener(type,event=>{event.preventDefault();stage.classList.add('dragover');});
 for(const type of ['dragleave','drop'])stage.addEventListener(type,event=>{event.preventDefault();stage.classList.remove('dragover');});stage.addEventListener('drop',event=>void addFiles([...event.dataTransfer.files]));
 function restore(value){pause();clips=clone(value.clips);selected=Math.min(value.selected,clips.length-1);position=value.position;cropping=false;draft=null;sync();if(clips.length)void loadAt(position);else{generation++;media.removeAttribute('src');media.load();}}
 q('videoUndo').addEventListener('click',()=>{redo.push(snapshot());restore(undo.pop());});q('videoRedo').addEventListener('click',()=>{undo.push(snapshot());restore(redo.pop());});
 q('videoClear').addEventListener('click',()=>{if(busy||loading||previewing)return;const before=snapshot();pause();generation++;clips=[];selected=-1;position=0;cropping=false;draft=null;remember(before);media.removeAttribute('src');media.load();sync();message('');});
 function mutate(fn,{reload=true}={}){if(!current()||busy||loading||previewing)return;pause();const before=snapshot();try{fn();if(M.total(clips)>3600)throw new Error(translateUI('مدة النتيجة تتجاوز ساعة. قلّل المقاطع.'));remember(before);position=M.clamp(position,offset(selected),offset(selected)+M.duration(current()));sync();audioSettings();if(reload)void loadAt(position);message('');}catch(error){clips=before.clips;selected=before.selected;position=before.position;sync();message(error.message,true);}}
 function trim(edge,value){const clip=current(),source=sources.get(clip.fileId),minimum=clip.speed/30;if(!Number.isFinite(value)||value<0||value>source.duration+.0001||edge==='start'&&value>clip.end-minimum+.000001||edge==='end'&&value<clip.start+minimum-.000001)throw new Error(translateUI('حدّد بداية ونهاية ضمن مدة الفيديو، بإطار واحد على الأقل.'));clip[edge]=Math.min(value,source.duration);}
 for(const [id,edge] of [['videoStart','start'],['videoEnd','end']])q(id).addEventListener('change',()=>mutate(()=>trim(edge,M.parseTime(q(id).value))));
 q('videoSpeed').addEventListener('change',()=>mutate(()=>{const value=Number(q('videoSpeed').value);if(current().end-current().start<value/30-.000001)throw new Error(translateUI('هذه اللقطة قصيرة لهذه السرعة.'));current().speed=value;}));
 q('videoAudio').addEventListener('change',()=>mutate(()=>current().audio=q('videoAudio').value,{reload:false}));
 q('videoVolume').addEventListener('input',()=>{if(!volumeBefore)volumeBefore=snapshot();current().volume=Number(q('videoVolume').value);audioSettings();volumeLabel();renderTimeline();updatePosition();state();});q('videoVolume').addEventListener('change',()=>{if(volumeBefore)remember(volumeBefore);volumeBefore=null;state();});
 q('videoSplit').addEventListener('click',()=>mutate(()=>{const result=M.split(clips,position,uid());if(!result)throw new Error(translateUI('حرّك المؤشر داخل اللقطة لتقسيمها.'));clips=result.clips;selected=result.index;}));
 for(const [id,direction] of [['videoEarlier',-1],['videoLater',1]])q(id).addEventListener('click',()=>mutate(()=>{const other=selected+direction;[clips[selected],clips[other]]=[clips[other],clips[selected]];selected=other;position=offset(selected);}));
 q('videoRemove').addEventListener('click',()=>{if(busy||loading||previewing)return;const before=snapshot();pause();clips.splice(selected,1);selected=Math.min(selected,clips.length-1);position=selected>=0?offset(selected):0;remember(before);sync();if(clips.length)void loadAt(position);else{generation++;media.removeAttribute('src');media.load();}message('');});
 // Edge drags stay captured by the stable timeline, even when the shot tiles redraw.
 timeline.addEventListener('pointerdown',event=>{const handle=event.target.closest('[data-edge]');if(!handle||busy||loading||previewing||cropping||event.button!==0)return;event.preventDefault();pause();selected=Number(handle.closest('[data-index]').dataset.index);const clip=current(),rect=handle.closest('[data-index]').getBoundingClientRect();trimDrag={id:event.pointerId,edge:handle.dataset.edge,x:event.clientX,before:snapshot(),start:clip.start,end:clip.end,scale:(clip.end-clip.start)/rect.width};timeline.setPointerCapture(event.pointerId);sync();});
 timeline.addEventListener('pointermove',event=>{if(!trimDrag||trimDrag.id!==event.pointerId)return;const c=current(),s=sources.get(c.fileId),d=(event.clientX-trimDrag.x)*trimDrag.scale,min=c.speed/30;if(trimDrag.edge==='start')c.start=M.clamp(trimDrag.start+d,0,c.end-min);else c.end=M.clamp(trimDrag.end+d,c.start+min,s.duration);position=offset(selected);sync();});
 function finishTrim(event,cancel=false){if(!trimDrag||trimDrag.id!==event.pointerId)return;const before=trimDrag.before;if(cancel)clips=before.clips;else remember(before);trimDrag=null;if(timeline.hasPointerCapture(event.pointerId))timeline.releasePointerCapture(event.pointerId);sync();void loadAt(position);}
 timeline.addEventListener('pointerup',event=>finishTrim(event));timeline.addEventListener('pointercancel',event=>finishTrim(event,true));
 timeline.addEventListener('keydown',event=>{const handle=event.target.closest('[data-edge]');if(!handle||!['ArrowLeft','ArrowRight'].includes(event.key)||busy||loading||previewing||cropping)return;event.preventDefault();selected=Number(handle.closest('[data-index]').dataset.index);const edge=handle.dataset.edge,delta=(event.key==='ArrowLeft'?-1:1)*(event.shiftKey?10:1)/30;mutate(()=>trim(edge,current()[edge]+delta));});
 function cancelCrop(){cropping=false;draft=null;drag=null;sync();}
 q('videoCrop').addEventListener('click',()=>{if(cropping){cancelCrop();return;}pause();cropping=true;draft=clone(current().crop);ratio=current().ratio||'free';sync();});q('videoCancelCrop').addEventListener('click',cancelCrop);
 q('videoApplyCrop').addEventListener('click',()=>{const next=clone(draft),key=ratio;cancelCrop();mutate(()=>{const source=sources.get(current().fileId);if(next.w*source.width<2||next.h*source.height<2)throw new Error(translateUI('منطقة القص صغيرة.'));current().crop=next;current().ratio=key;},{reload:false});});
 q('videoCropRatio').addEventListener('change',()=>{ratio=q('videoCropRatio').value;const source=sources.get(current().fileId);draft=R.cropForRatio(source.width,source.height,ratio,draft);draw();});
 function point(event){const r=canvas.getBoundingClientRect();return {x:M.clamp((event.clientX-r.left)/r.width,0,1),y:M.clamp((event.clientY-r.top)/r.height,0,1)};}
 canvas.addEventListener('pointerdown',event=>{if(!cropping||busy||previewing||event.button!==0)return;event.preventDefault();canvas.focus({preventScroll:true});const at=point(event),r=canvas.getBoundingClientRect(),hit=R.hitCrop(draft,at,r.width,r.height);drag={id:event.pointerId,start:at,before:clone(draft),mode:hit};if(['nw','ne','sw','se'].includes(hit))drag.anchor={x:hit.includes('w')?draft.x+draft.w:draft.x,y:hit.includes('n')?draft.y+draft.h:draft.y};canvas.setPointerCapture(event.pointerId);});
 canvas.addEventListener('pointermove',event=>{if(!cropping)return;const r=canvas.getBoundingClientRect();if(!drag){canvas.style.cursor={nw:'nwse-resize',se:'nwse-resize',ne:'nesw-resize',sw:'nesw-resize',move:'move',draw:'crosshair'}[R.hitCrop(draft,point(event),r.width,r.height)];return;}const at=point(event),source=sources.get(current().fileId);if(drag.mode==='move')draft=R.moveCrop(drag.before,at.x-drag.start.x,at.y-drag.start.y);else draft=R.cropFromDrag(drag.anchor||drag.start,at,ratio,source.width,source.height)||draft;draw();});
 for(const type of ['pointerup','pointercancel'])canvas.addEventListener(type,event=>{if(!drag)return;if(type==='pointercancel')draft=drag.before;drag=null;if(canvas.hasPointerCapture(event.pointerId))canvas.releasePointerCapture(event.pointerId);draw();});
 canvas.addEventListener('keydown',event=>{if(!cropping)return;if(event.key==='Escape'){event.preventDefault();cancelCrop();}else if(event.key==='Enter'){event.preventDefault();q('videoApplyCrop').click();}else if(['ArrowLeft','ArrowRight','ArrowUp','ArrowDown'].includes(event.key)){event.preventDefault();const source=sources.get(current().fileId),step=event.shiftKey?10:1;draft=R.moveCrop(draft,(event.key==='ArrowRight'?step:event.key==='ArrowLeft'?-step:0)/source.width,(event.key==='ArrowDown'?step:event.key==='ArrowUp'?-step:0)/source.height);draw();}});
 q('videoForm').addEventListener('submit',event=>event.preventDefault());
 async function save(mode){
  if(!current()||busy||loading||previewing||cropping)return;pause();busy=true;submitting=true;updateButton();state();message(translateUI('جارٍ إرسال الفيديو للحفظ…'));
  try{const ids=[...new Set(clips.map(c=>c.fileId))];await api('/api/jobs',{files:ids,tool:'video_edit',format:'mp4',options:{mode,clips:clips.map(({fileId,start,end,speed,audio,volume,crop})=>({fileId,start,end,speed,audio,volume,crop:clone(crop)}))}});message(mode==='parts'?translateUI('بدأ حفظ الأجزاء. تابعها في عمليات التحويل.'):translateUI('بدأ حفظ الفيديو. تابعه في عمليات التحويل.'));await pollJobs();}
  catch(error){message(error.message,true);}finally{busy=false;submitting=false;updateButton();state();}
 }
 q('videoSave').addEventListener('click',()=>void save('merge'));q('videoSaveParts').addEventListener('click',()=>void save('parts'));
 document.addEventListener('muhawwil:view',event=>{if(event.detail!=='video')pause();else{state();draw();}});
 document.addEventListener('keydown',event=>{if(q('videoEditorView').hidden||event.ctrlKey||event.metaKey||event.altKey||event.target.closest('input,select,textarea,button,[contenteditable]')||busy||loading||previewing||cropping)return;if(event.code==='Space'){event.preventDefault();q('videoPlay').click();}else if(event.code==='KeyS'&&!q('videoSplit').disabled){event.preventDefault();q('videoSplit').click();}});
 window.addEventListener('blur',pause);document.addEventListener('visibilitychange',()=>{if(document.hidden)pause();});new ResizeObserver(()=>{if(!trimDrag&&!scrub){renderTimeline();updatePosition();state();}draw();}).observe(stage);
 window.addEventListener('pagehide',()=>{pause();generation++;thumbnailClosed=true;for(const entry of thumbs.values())for(const frame of entry.frames)URL.revokeObjectURL(frame.url);audioContext?.close();},{once:true});sync();
})();

