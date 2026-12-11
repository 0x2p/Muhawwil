'use strict';
(()=>{
 const q=id=>document.getElementById(id),canvas=q('editorCanvas'),stage=q('editorStage'),clone=value=>JSON.parse(JSON.stringify(value));canvas.tabIndex=0;
 const adjustmentIds={exposure:'editExposure',contrast:'editContrast',saturation:'editSaturation'};
 let photo=null,sourceBlob=null,sourceName='',scene=null,undo=[],redo=[],busy=false,loading=false,cropping=false,cropDraft=null,draftRatio='free',controlBefore=null,drag=null,frame=0,cache={};
 function defaults(width,height,format='png'){const crop={x:0,y:0,w:1,h:1};return {crop,ratio:'free',adjustments:{exposure:0,contrast:100,saturation:100},output:ImageRenderer.outputForCrop(width,height,crop),format};}
 const createCanvas=(width,height)=>{const el=document.createElement('canvas');el.width=width;el.height=height;return el;};
 function message(text,error=false){q('editorStatus').textContent=text;q('editorStatus').classList.toggle('error',error);}
 function controlsState(){
  document.body.dataset.photoInUse=String(Boolean(photo || loading || busy));
  const ready=!!photo&&!busy&&!loading;q('editorFields').disabled=!ready;q('editorSave').disabled=!ready;q('editorUndo').disabled=!ready||!undo.length;q('editorRedo').disabled=!ready||!redo.length;q('editorReset').disabled=!ready;q('editorInput').disabled=busy||loading;
  q('editorRemove').hidden=!photo;q('editorRemove').disabled=!ready;
  for(const id of ['editorCrop','editorApplyCrop','editorCancelCrop','editorCropRatio'])q(id).disabled=!ready;
  q('editorCrop').setAttribute('aria-pressed',String(cropping));q('editorCropActions').hidden=!cropping;canvas.style.cursor=cropping?'crosshair':'default';
 }
 function push(before){if(!before||JSON.stringify(before)===JSON.stringify(scene))return;undo.push(before);if(undo.length>40)undo.shift();redo=[];controlsState();}
 function sync(){
  q('editorCropRatio').value=cropping?draftRatio:scene?.ratio||'free';
  for(const [name,id] of Object.entries(adjustmentIds))q(id).value=scene?.adjustments[name]??(name==='exposure'?0:100);
  for(const id of Object.values(adjustmentIds)){const input=q(id);q(id+'Value').value=input.value;input.style.setProperty('--editor-range-fill',((Number(input.value)-Number(input.min))/(Number(input.max)-Number(input.min))*100)+'%');}
  controlsState();
 }
 function render(){
  frame=0;if(!photo||!scene)return;
  try{const preview=cropping?{...scene,crop:cropDraft}:scene;ImageRenderer.render(canvas,photo,preview,{limit:1000,createCanvas,cropPreview:cropping,cache});q('editorEmpty').hidden=true;canvas.hidden=false;const size=cropping?ImageRenderer.outputForCrop(photo.naturalWidth,photo.naturalHeight,cropDraft):scene.output;q('editorHint').textContent=(cropping?translateUI('حرّك التحديد أو اسحب زواياه، ثم اضغط تطبيق. · '):'')+size.width+' × '+size.height+' px';}
  catch(error){message(error.message,true);}
 }
 function redraw(){if(!frame)frame=requestAnimationFrame(render);}
 async function upload(file){
  if(!config)throw new Error(translateUI('انتظر جاهزية البرنامج، ثم اختر الصورة.'));if(file.size>64*1048576)throw new Error(translateUI('حجم الصورة أكبر من المسموح. قلّل حجمها وحاول مرة ثانية.'));
  const response=await fetch('/api/files',{method:'POST',headers:{'X-Muhawwil-Token':config.token,'X-Filename':encodeURIComponent(file.name),'Content-Type':'application/octet-stream'},body:file}),meta=await response.json();if(!response.ok)throw new Error(meta.error||translateUI('تعذّر قراءة الصورة.'));return meta;
 }
 async function load(file){
  if(!file||busy||loading)return;loading=true;uploading++;updateButton();controlsState();message(translateUI('جارٍ فتح الصورة…'));
  try{
   const meta=await upload(file);if(!config.tools.find(tool=>tool.id==='image_edit')?.inputs.includes(meta.format))throw new Error(translateUI('اختر ملف صورة مناسب.'));
   const response=await fetch('/api/files/'+meta.id+'/editor',{headers:{'X-Muhawwil-Token':config.token}});if(!response.ok){const value=await response.json();throw new Error(value.error||translateUI('تعذّر فتح الصورة.'));}
   const blob=await response.blob(),url=URL.createObjectURL(blob),image=new Image();try{image.src=url;await image.decode();}finally{URL.revokeObjectURL(url);}
   photo=image;sourceBlob=blob;sourceName=file.name;scene=defaults(photo.naturalWidth,photo.naturalHeight,['jpg','webp'].includes(meta.format)?meta.format:'png');undo=[];redo=[];cropping=false;cropDraft=null;draftRatio='free';controlBefore=null;drag=null;cache={};q('editorFileName').textContent=file.name;sync();redraw();message(meta.frames>1?translateUI('فتحنا الإطار الأول. الأصل بكل إطاراته يبقى محفوظًا.'):'');
  }catch(error){message(error.message,true);}
  finally{loading=false;uploading--;updateButton();controlsState();}
 }
 q('editorInput').addEventListener('change',event=>{const file=event.target.files[0];event.target.value='';void load(file);});
 for(const type of ['dragenter','dragover'])stage.addEventListener(type,event=>{event.preventDefault();stage.classList.add('dragover');});
 for(const type of ['dragleave','drop'])stage.addEventListener(type,event=>{event.preventDefault();stage.classList.remove('dragover');});
 stage.addEventListener('drop',event=>{if(event.dataTransfer.files.length!==1){message(translateUI('اختر صورة واحدة للتعديل كل مرة.'),true);return;}void load(event.dataTransfer.files[0]);});
 function cancelCrop(){cropping=false;cropDraft=null;drag=null;sync();redraw();}
 q('editorCrop').addEventListener('click',()=>{if(!photo||busy||loading)return;if(cropping){cancelCrop();return;}cropDraft=clone(scene.crop);draftRatio=scene.ratio||'free';cropping=true;sync();redraw();});
 q('editorCancelCrop').addEventListener('click',cancelCrop);
 q('editorApplyCrop').addEventListener('click',()=>{if(!scene||!cropDraft||busy||loading)return;const before=clone(scene);scene.crop=clone(cropDraft);scene.ratio=draftRatio;scene.output=ImageRenderer.outputForCrop(photo.naturalWidth,photo.naturalHeight,scene.crop);cropping=false;cropDraft=null;drag=null;push(before);sync();message('');redraw();});
 q('editorCropRatio').addEventListener('change',()=>{if(!cropping||!photo||busy||loading)return;draftRatio=q('editorCropRatio').value;cropDraft=ImageRenderer.cropForRatio(photo.naturalWidth,photo.naturalHeight,draftRatio,cropDraft);drag=null;redraw();});
 function point(event){const rect=canvas.getBoundingClientRect();return {x:ImageRenderer.clamp((event.clientX-rect.left)/rect.width,0,1),y:ImageRenderer.clamp((event.clientY-rect.top)/rect.height,0,1)};}
 function hoverCursor(event){if(!cropping||drag)return;const rect=canvas.getBoundingClientRect(),hit=ImageRenderer.hitCrop(cropDraft,point(event),rect.width,rect.height);canvas.style.cursor={nw:'nwse-resize',se:'nwse-resize',ne:'nesw-resize',sw:'nesw-resize',move:'move',draw:'crosshair'}[hit];}
 canvas.addEventListener('pointerdown',event=>{
  if(!cropping||busy||loading||event.button!==0)return;event.preventDefault();canvas.focus({preventScroll:true});const at=point(event),rect=canvas.getBoundingClientRect(),hit=ImageRenderer.hitCrop(cropDraft,at,rect.width,rect.height);
  drag={id:event.pointerId,start:at,before:clone(cropDraft),mode:hit};
  if(['nw','ne','sw','se'].includes(hit))drag.anchor={x:hit.includes('w')?cropDraft.x+cropDraft.w:cropDraft.x,y:hit.includes('n')?cropDraft.y+cropDraft.h:cropDraft.y};
  canvas.setPointerCapture(event.pointerId);
 });
 function updateDrag(event){
  if(!drag||drag.id!==event.pointerId||!cropDraft)return;const at=point(event);
  if(drag.mode==='move')cropDraft=ImageRenderer.moveCrop(drag.before,at.x-drag.start.x,at.y-drag.start.y);
  else{const crop=ImageRenderer.cropFromDrag(drag.anchor||drag.start,at,draftRatio,photo.naturalWidth,photo.naturalHeight);if(crop)cropDraft=crop;}
  redraw();
 }
 canvas.addEventListener('pointermove',event=>{if(drag)updateDrag(event);else hoverCursor(event);});
 canvas.addEventListener('pointerup',event=>{if(drag?.id!==event.pointerId)return;updateDrag(event);drag=null;if(canvas.hasPointerCapture(event.pointerId))canvas.releasePointerCapture(event.pointerId);redraw();});
 canvas.addEventListener('pointercancel',event=>{if(drag?.id===event.pointerId){cropDraft=drag.before;drag=null;redraw();}});
 canvas.addEventListener('lostpointercapture',()=>{if(drag){cropDraft=drag.before;drag=null;redraw();}});
 q('editorRemove').addEventListener('click',()=>{
  if(busy||loading)return;const capture=drag?.id;drag=null;if(capture!==undefined&&canvas.hasPointerCapture(capture))canvas.releasePointerCapture(capture);
  if(frame)cancelAnimationFrame(frame);frame=0;photo=null;sourceBlob=null;sourceName='';scene=null;undo=[];redo=[];cropping=false;cropDraft=null;draftRatio='free';controlBefore=null;cache={};canvas.width=1;canvas.height=1;canvas.hidden=true;q('editorEmpty').hidden=false;q('editorFileName').textContent='';q('editorHint').textContent='';q('editorInput').value='';message('');sync();
 });
 function travel(from,to){if(!scene||!from.length||busy||loading)return;if(cropping)cancelCrop();to.push(clone(scene));scene=from.pop();controlBefore=null;cache={};sync();redraw();}
 q('editorUndo').addEventListener('click',()=>travel(undo,redo));q('editorRedo').addEventListener('click',()=>travel(redo,undo));
 q('editorReset').addEventListener('click',()=>{if(!photo||busy||loading)return;const before=clone(scene);scene=defaults(photo.naturalWidth,photo.naturalHeight,scene.format);cropping=false;cropDraft=null;draftRatio='free';drag=null;controlBefore=null;push(before);cache={};sync();message('');redraw();});
 for(const [key,id] of Object.entries(adjustmentIds)){
  q(id).addEventListener('input',()=>{if(!scene||busy||loading)return;if(!controlBefore)controlBefore=clone(scene);scene.adjustments[key]=Number(q(id).value);sync();message('');redraw();});
  q(id).addEventListener('change',()=>{push(controlBefore);controlBefore=null;});q(id).addEventListener('blur',()=>{if(controlBefore){push(controlBefore);controlBefore=null;}});
 }
 window.addEventListener('keydown',event=>{
  if(q('imageEditorView').hidden||q('dialog').open||!photo||busy||loading||event.target.closest('input,textarea,select,[contenteditable]'))return;
  const key=event.key.toLowerCase();
  if((event.ctrlKey||event.metaKey)&&key==='z'){event.preventDefault();event.shiftKey?travel(redo,undo):travel(undo,redo);}
  else if((event.ctrlKey||event.metaKey)&&key==='y'){event.preventDefault();travel(redo,undo);}
  else if(event.key==='Escape'&&cropping){event.preventDefault();cancelCrop();}
  else if(event.key==='Enter'&&cropping){event.preventDefault();q('editorApplyCrop').click();}
  else if(cropping&&['ArrowLeft','ArrowRight','ArrowUp','ArrowDown'].includes(event.key)){
   event.preventDefault();const amount=event.shiftKey?10:1,dx=event.key==='ArrowLeft'?-amount/photo.naturalWidth:event.key==='ArrowRight'?amount/photo.naturalWidth:0,dy=event.key==='ArrowUp'?-amount/photo.naturalHeight:event.key==='ArrowDown'?amount/photo.naturalHeight:0;cropDraft=ImageRenderer.moveCrop(cropDraft,dx,dy);redraw();
  }
 });
 async function exportBlob(){return new Promise((resolve,reject)=>{
  const worker=new Worker('/image-export-worker.js'),timer=setTimeout(()=>{worker.terminate();reject(new Error(translateUI('استغرق تجهيز الصورة وقتًا طويلًا. جرّب مقاسًا أصغر.')));},60000);
  worker.onmessage=event=>{clearTimeout(timer);worker.terminate();event.data.error?reject(new Error(translateUI(event.data.error))):resolve(event.data.blob);};worker.onerror=()=>{clearTimeout(timer);worker.terminate();reject(new Error(translateUI('تعذّر تجهيز الصورة. جرّب صورة أصغر.')));};worker.postMessage({source:sourceBlob,state:clone(scene)});
 });}
 q('editorForm').addEventListener('submit',async event=>{
  event.preventDefault();if(!scene||!photo||busy||loading)return;
  try{
   if(cropping)throw new Error(translateUI('طبّق القص أو تراجع عنه قبل الحفظ.'));ImageRenderer.validate(scene);busy=true;submitting=true;updateButton();controlsState();message(translateUI('جارٍ تجهيز نسختك…'));
   const blob=await exportBlob(),stem=sourceName.replace(/\.[^.]+$/,'')||'image',meta=await upload(new File([blob],stem+'.png',{type:'image/png'}));await api('/api/jobs',{files:[meta.id],tool:'image_edit',format:scene.format,options:{quality:92}});message(translateUI('أُضيفت نسختك لعمليات التحويل. الأصل محفوظ.'));toast(translateUI('جارٍ حفظ الصورة المعدّلة.'));await pollJobs();
  }catch(error){message(error.message,true);toast(error.message,true);}finally{busy=false;submitting=false;updateButton();controlsState();}
 });
 document.addEventListener('muhawwil:view',()=>{if(!q('imageEditorView').hidden)redraw();});window.addEventListener('resize',redraw);sync();
})();
