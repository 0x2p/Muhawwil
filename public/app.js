'use strict';
const $=s=>document.querySelector(s);
const paths={video:'M3 5h12v14H3z M15 10l6-4v12l-6-4',scissors:'M9 9l11 11 M9 15L20 4 M9 7a3 3 0 1 1-6 0 3 3 0 0 1 6 0z M9 17a3 3 0 1 1-6 0 3 3 0 0 1 6 0z',speaker:'M3 9h4l5-5v16l-5-5H3z M16 8a6 6 0 0 1 0 8 M19 5a10 10 0 0 1 0 14',mute:'M3 9h4l5-5v16l-5-5H3z M16 9l5 6 M16 15l5-6',triangle:'M7 4l14 8-14 8z',pause:'M7 4v16 M17 4v16',edit:'M14 5l5 5 M4 20l5-1L21 7a2 2 0 0 0-5-5L4 14z',crop:'M6 3v15h15 M3 6h15v15',arrow:'M4 20L20 4 M9 4h11v11',rect:'M4 4h16v16H4z',ellipse:'M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0z',text:'M4 5h16 M12 5v15 M8 20h8',number:'M9 4v16 M15 4v16 M4 9h16 M4 15h16',cursor:'M5 3l14 9-7 1-3 7z',undo:'M4 10l5-5 M4 10l5 5 M4 10h9a6 6 0 0 1 6 6v3',redo:'M20 10l-5-5 M20 10l-5 5 M20 10h-9a6 6 0 0 0-6 6v3',trash:'M4 7h16 M9 7V4h6v3 M6 7l1 14h10l1-14 M10 11v6 M14 11v6',heart:'M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.7l-1.1-1.1a5.5 5.5 0 0 0-7.8 7.8L12 21l8.8-8.6a5.5 5.5 0 0 0 0-7.8z',compress:'M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z M14 2v6h6 M10 3v2h2v2h-2v2h2v2h-2v2 M10 16h3v3h-3z',reset:'M3 10a9 9 0 1 1 2 8 M3 4v6h6',settings:'M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8 M9 3h6l1 3 3 1 2 5-2 5-3 1-1 3H9l-1-3-3-1-2-5 2-5 3-1z',folder:'M3 6h7l2 2h9v12H3z M3 6V4h7l2 2',keyboard:'M3 5h18v14H3z M6 9h1 M10 9h1 M14 9h1 M18 9h.01 M6 12h1 M10 12h1 M14 12h1 M18 12h.01 M7 16h10',grid:'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',image:'M4 3h16a1 1 0 0 1 1 1v16a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1z M3 16l5-5 5 5 3-3 5 5 M16 7h.01',file:'M14 2H5v20h14V7z M14 2v6h5 M8 12h8 M8 16h6',table:'M3 4h18v16H3z M3 10h18 M9 4v16',archive:'M3 3h18v5H3z M5 8v13h14V8 M10 12h4',play:'M5 3h14v18H5z M10 8l6 4-6 4z',clock:'M12 8v5l3 2 M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0z',help:'M9 9a3 3 0 0 1 6 0c0 2-3 2-3 4 M12 17h.01 M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0z',shield:'M12 2l8 4v6c0 5-8 10-8 10S4 17 4 12V6z M8 11l3 3 5-5',moon:'M20 15A9 9 0 0 1 9 4a9 9 0 1 0 11 11z',sun:'M12 3v1 M12 20v1 M3 12h1 M20 12h1 M5.6 5.6l.7.7 M17.7 17.7l.7.7 M5.6 18.4l.7-.7 M17.7 6.3l.7-.7 M16 12a4 4 0 1 1-8 0 4 4 0 0 1 8 0z',upload:'M12 16V3 M7 8l5-5 5 5 M4 16v5h16v-5',plus:'M12 5v14 M5 12h14',check:'M5 12l4 4L19 6',swap:'M4 7h16l-4-4 M20 17H4l4 4 M20 7l-4 4 M4 17l4-4',search:'M21 21l-5-5 M18 10a8 8 0 1 1-16 0 8 8 0 0 1 16 0z',layers:'M12 3L2 8l10 5 10-5z M2 12l10 5 10-5 M2 16l10 5 10-5',close:'M6 6l12 12 M6 18L18 6',up:'M6 14l6-6 6 6',down:'M6 10l6 6 6-6',download:'M12 3v13 M7 11l5 5 5-5 M4 17v4h16v-4',eye:'M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12z M15 12a3 3 0 1 1-6 0 3 3 0 0 1 6 0z'};
function icon(name){return `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${paths[name]||paths.file}"/></svg>`;}
function icons(root=document){root.querySelectorAll('[data-icon]').forEach(el=>el.innerHTML=icon(el.dataset.icon));}
function node(tag,text,cls){const el=document.createElement(tag);if(text!==undefined)el.textContent=text;if(cls)el.className=cls;return el;}
function action(label,fn,cls='button'){const el=node('button',label,cls);el.type='button';el.addEventListener('click',fn);return el;}
let workspaceMode='convert';
let config,files=[],selectedTool='image',group='all',jobSnapshot='',uploading=0,manualTool=false,availableRoutes=[],pollingJobs=false,jobsLoaded=false,submitting=false,activeOperations=0,activityTotal=0,resettingActivity=false,activityVersion=0;
const notified=new Set();let toastTimer;
function toast(text,error=false){const el=$('#toast');el.textContent=text;el.classList.toggle('error',error);el.hidden=false;clearTimeout(toastTimer);toastTimer=setTimeout(()=>el.hidden=true,6500);}
function announce(text){$('#announcement').textContent=text;}
function size(n){return n>=1048576?`${(n/1048576).toFixed(1)} MB`:n>=1024?`${(n/1024).toFixed(1)} KB`:`${n} B`;}
async function api(url,body){const headers={'X-Muhawwil-Token':config?.token||''};if(body!==undefined)headers['Content-Type']='application/json';const r=await fetch(url,{method:body===undefined?'GET':'POST',headers,body:body===undefined?undefined:JSON.stringify(body)});const value=await r.json();if(!r.ok)throw new Error(value.error||translateUI('تعذر الاتصال بالخدمة المحلية.'));return value;}
const appearanceTrigger = $('#appearanceTrigger');
const appearanceOptions = $('#appearanceOptions');
const appearanceChoices = Array.from(appearanceOptions.querySelectorAll('[data-theme-choice]'));
let currentTheme = 'light';

appearanceOptions.addEventListener('beforetoggle', event => {
 const isOpen = event.newState === 'open';
 appearanceTrigger.setAttribute('aria-expanded', String(isOpen));
 if (isOpen) {
  const anchor = appearanceTrigger.getBoundingClientRect();
  appearanceOptions.style.top = `${anchor.bottom + 8}px`;
  appearanceOptions.style.left = `${anchor.left}px`;
 }
});
function setTheme(theme) {
 if (!['light', 'dark'].includes(theme)) theme = 'light';
 document.body.classList.toggle('dark', theme === 'dark');
 currentTheme = theme;
 for (const choice of appearanceChoices) {
  const selected = choice.dataset.themeChoice === theme;
  choice.setAttribute('aria-pressed', String(selected));
  if (selected) $('#appearanceLabel').textContent = choice.textContent.trim();
 }
 try { localStorage.setItem('muhawwil-theme', theme); } catch {}
}
try { setTheme(localStorage.getItem('muhawwil-theme')); } catch {}
icons();
function compatible(tool){return files.every(f=>!f.meta||tool.inputs.includes('*')||tool.inputs.includes(f.meta.format));}
function tool(){return config.tools.find(t=>t.id===selectedTool);}
function renderCategories(){const list=$('#categories');list.replaceChildren();for(const g of config.groups){const btn=action(g.label,()=>{group=g.id;$('#breadcrumb').textContent=g.label;renderCategories();renderTools();},'nav-item'+(group===g.id?' active':''));const wrap=node('span',undefined,'nav-icon');wrap.innerHTML=icon(g.icon);btn.prepend(wrap);btn.setAttribute('aria-current',group===g.id?'page':'false');list.append(btn);}}
function renderTools(){const search=$('#toolSearch').value.trim().toLowerCase();const list=$('#toolGrid');list.replaceChildren();const items=config.tools.filter(t=>!['compress','image_edit','video_edit'].includes(t.id)&&(group==='all'||t.group===group)&&(!search||[t.label,t.description,...t.inputs,...t.outputs].join(' ').toLowerCase().includes(search)));for(const t of items){const card=action('',()=>selectTool(t.id,true),'tool-card'+(t.id===selectedTool?' selected':''));const sym=node('span',undefined,'tool-icon');sym.innerHTML=icon(config.groups.find(g=>g.id===t.group)?.icon);const desc=node('div');desc.append(node('b',t.label),node('small',t.description));card.append(sym,desc,node('span','←','arrow'));card.setAttribute('aria-pressed',String(t.id===selectedTool));if(files.some(f=>f.meta)&&!compatible(t)){card.disabled=true;card.title=translateUI('أضف ملفات من نوع مناسب لهذه الأداة');}list.append(card);}$('#noTools').hidden=items.length>0;}
$('#toolSearch').addEventListener('input',renderTools);
function renderToolOptions(){
 const select=$('#toolSelect'),available=config.tools.filter(compatible),pdf=files.length>0&&files.every(file=>file.meta?.format==='pdf');
 const special=pdf?available.filter(item=>['pdf_merge','pdf_pages','pdf_split','pdf_compress','pdf_extract'].includes(item.id)):[];
 if(manualTool&&!special.some(item=>item.id===selectedTool))manualTool=false;
 select.replaceChildren();const auto=node('option',translateUI('تحويل الصيغة'));auto.value='auto';select.append(auto);
 for(const item of special){const option=node('option',item.label);option.value=item.id;select.append(option);}
 $('#toolMode').hidden=!special.length;
 renderFormats();select.value=manualTool?selectedTool:'auto';renderOptions();renderTools();updateButton();
}
function selectTool(id,scroll=false){selectedTool=id;manualTool=id!=='auto';renderToolOptions();if(scroll)$('#workspace').scrollIntoView({behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth',block:'start'});}
$('#toolSelect').addEventListener('change',event=>selectTool(event.target.value));
function renderFormats(){
 const formats=files.filter(f=>f.meta).map(f=>f.meta.format),select=$('#formatSelect'),previous=select.value;
 $('#sourceFormat').textContent=ConversionFlow.sourceLabel(formats);
 availableRoutes=ConversionFlow.routes(config.tools,formats).filter(route=>!(route.format==='mp3'&&files.some(file=>file.meta?.hasAudio===false))); 
 const outputs=formats.length?(manualTool?(tool()?.outputs||[]):availableRoutes.map(r=>r.format)):[];
 select.replaceChildren();for(const f of outputs){const opt=node('option',f.toUpperCase());opt.value=f;select.append(opt);}
 if(outputs.includes(previous))select.value=previous;
 if(!outputs.length){const opt=node('option','—');opt.value='';select.append(opt);}
 select.disabled=workspaceMode==='compress'||!outputs.length||uploading>0;
 if(!manualTool&&outputs.length)selectedTool=availableRoutes.find(r=>r.format===select.value).tool;
 $('#toolDescription').textContent=tool()?.description||'';
}
$('#formatSelect').addEventListener('change',()=>{
 const previousTool=selectedTool;
 if(!manualTool){selectedTool=availableRoutes.find(r=>r.format===$('#formatSelect').value)?.tool||'';$('#toolSelect').value='auto';}
 $('#toolDescription').textContent=tool()?.description||'';renderOptions();renderTools();updateButton();
});
function field(label,name,type='text',value='',attrs={}){const box=node('div');const lab=node('label',label);lab.htmlFor='opt-'+name;box.append(lab);let el;if(type==='select'){el=node('select');for(const [v,text] of value){const op=node('option',text);op.value=v;el.append(op);}}else{el=node('input');el.type=type;el.value=value;}el.id='opt-'+name;el.name=name;for(const [k,v] of Object.entries(attrs))el.setAttribute(k,v);box.append(el);return box;}
function pair(...fields){const wrap=node('div',undefined,'option-pair');wrap.append(...fields);return wrap;}
function renderOptions(){
 const box=$('#options');box.replaceChildren();if(workspaceMode==='compress'||!files.some(file=>file.meta))return;
 const id=selectedTool,format=$('#formatSelect').value;
 if(['image','icon','images_pdf'].includes(id)){
  box.append(pair(field(translateUI('العرض px'),'width','number','',{min:1,max:8192,placeholder:translateUI('تلقائي')}),field(translateUI('الارتفاع px'),'height','number','',{min:1,max:8192,placeholder:translateUI('تلقائي')})));
  if(['jpg','webp','avif','heic'].includes(format))box.append(field(translateUI('الجودة'),'quality','select',[['85',translateUI('متوازنة')],['95',translateUI('عالية')],['100',translateUI('أعلى جودة')],['65',translateUI('حجم أصغر')]]));
  if(files.some(file=>file.meta?.format==='ico')){const sizes=[...new Set(files.flatMap(file=>file.meta?.iconSizes?.map(size=>size[0])||[]))].sort((a,b)=>b-a);box.append(field(translateUI('مقاس ICO'),'iconSize','select',sizes.map(size=>[String(size),`${size} × ${size}`])));}
 }
 if(['pdf_images','pdf_document','pdf_pages','pdf_split','pdf_text','pdf_extract'].includes(id))box.append(field(translateUI('الصفحات'),'pages','text','',{placeholder:translateUI('كل الصفحات أو 1-3,5'),dir:'ltr'}));
 if(['pdf_images','slides'].includes(id)&&['png','jpg'].includes(format)||id==='pdf_document'&&format==='pptx')box.append(field(translateUI('الدقة'),'dpi','select',[['300','300 DPI'],['150','150 DPI'],['72','72 DPI']]));
 if(['pdf_pages','pdf_images','pdf_merge','pdf_split'].includes(id))box.append(field(translateUI('تدوير'),'rotation','select',[['0',translateUI('دون تدوير')],['90','90°'],['180','180°'],['270','270°']]));
 if(id==='images_pdf')box.append(pair(field(translateUI('مقاس الصفحة'),'pageSize','select',[['a4','A4'],['image',translateUI('بحجم الصورة')]]),field(translateUI('اتجاه الصفحة'),'orientation','select',[['portrait',translateUI('عمودي')],['landscape',translateUI('أفقي')]])));
 if(id==='table'||id==='spreadsheet'&&['csv','tsv'].includes(format)){
  if(format==='csv')box.append(field(translateUI('فاصل CSV'),'delimiter','select',[[',',translateUI('فاصلة ,')],[';',translateUI('فاصلة منقوطة ;')],['\t','Tab']]));
  const workbook=files.filter(file=>file.meta?.sheets?.length);if(workbook.length===1)box.append(field(translateUI('ورقة العمل'),'sheet','select',workbook[0].meta.sheets.map(name=>[name,name])));
 }
 if(id==='subtitles'&&format!=='txt')box.append(field(translateUI('إزاحة التوقيت بالثواني'),'timeShift','number',0,{min:-86400,max:86400,step:0.1}));
 if(['media_audio','media_video'].includes(id)&&['mp3','m4a','ogg','opus','wma'].includes(format))box.append(field(translateUI('جودة الصوت'),'bitrate','select',[['192','192 kbps'],['320','320 kbps'],['128','128 kbps'],['64','64 kbps']]));
}
function options(){const value={};$('#options').querySelectorAll('input,select').forEach(el=>{if(el.value!=='')value[el.name]=el.value;});return value;}
function updateButton(){
 const compress=workspaceMode==='compress',engine=config?.tools.find(t=>t.id==='compress');
 const supported=!compress||files.every(f=>f.meta&&engine?.inputs.includes(f.meta.format));
 const good=files.length>0&&files.every(f=>f.meta&&!f.error)&&uploading===0&&!submitting&&supported&&(compress||!!tool()&&!!$('#formatSelect').value);
 $('#convertBtn').disabled=compress||!good;$('#compressBtn').disabled=!compress||!good;
 $('#clearRuntime').disabled=activeOperations>0||uploading>0||submitting;$('#resetActivity').disabled=!activityTotal||activeOperations>0||submitting||resettingActivity;
 $('#convertHint').textContent=uploading?translateUI('جارٍ فحص الملفات…'):files.some(f=>f.error)?translateUI('أزل الملفات اللي تعذّر فحصها عشان تكمل.'):!supported?translateUI('الضغط متاح للصور والفيديو والصوت وPDF. أزل الملفات غير المدعومة.'):!compress&&files.length&&!$('#formatSelect').value?translateUI('ما فيه تحويل متاح لهالملفات مع بعض.'):'';
 if(compress){
  $('#compressionDimensions').hidden=!files.some(f=>['jpg','png','webp','heic','avif','tiff','bmp','ico','gif'].includes(f.meta?.format)&&!(f.meta?.frames>1));
  for(const id of ['compressionWidth','compressionHeight'])$('#'+id).disabled=$('#compressionDimensions').hidden;
  const formats=files.map(f=>f.meta?.format),notes=[];
  if(formats.some(f=>['mp4','mov','mkv','webm','avi','wmv'].includes(f))||files.some(f=>f.meta?.format==='gif'&&f.meta.frames>1))notes.push(translateUI('الفيديو إلى MP4'));
  if(formats.some(f=>['wav','flac','aiff','aac'].includes(f)))notes.push(translateUI('الصوت إلى MP3 عند الحاجة'));
  if(formats.some(f=>['bmp','ico'].includes(f)))notes.push(translateUI('BMP وICO إلى PNG'));
  $('#compressionFormatNote').textContent=notes.length?notes.join(' · ')+translateUI('. ملفاتك الأصلية محفوظة.'):translateUI('ملفاتك الأصلية محفوظة.');
 }
 scheduleCompressionEstimate();
}
function setWorkspaceMode(view){
 workspaceMode=view;if(!['convert','compress'].includes(view)){document.body.classList.remove('compression-mode');scheduleCompressionEstimate();return;}
 const compress=view==='compress';$('#workspaceTitle').textContent=compress?translateUI('ضغط الملفات'):translateUI('تحويل الملفات');$('#workspaceSubtitle').textContent=compress?'':translateUI('اختر ملفاتك، ثم الصيغة.');$('#workspaceSubtitle').hidden=compress;$('#outputHeading').textContent=compress?translateUI('إعدادات الضغط'):translateUI('صيغة الإخراج');$('#workspace').setAttribute('aria-label',compress?translateUI('ضغط الملفات'):translateUI('تحويل الملفات'));
 $('#compressionControls').hidden=!compress;$('.conversion-row').hidden=compress;$('.conversion-controls').hidden=compress;
 for(const el of $('#compressionControls').querySelectorAll('input,select'))el.disabled=!compress;
 document.body.classList.toggle('compression-mode',compress);syncCompressionControls();
 if(config){renderToolOptions();$('#formatSelect').disabled=compress||!$('#formatSelect').value||uploading>0;}
 updateButton();
}
function compressionOptions(){
 const value={strength:$('#compressionStrength').value};
 if($('#compressionTargetEnabled').checked)value.targetBytes=Math.floor(Number($('#compressionTarget').value)*Number($('#compressionUnit').value));
 if(!$('#compressionDimensions').hidden)for(const [id,name] of [['compressionWidth','width'],['compressionHeight','height']])if($('#'+id).value)value[name]=$('#'+id).value;
 return value;
}
function syncCompressionControls(){
 const enabled=$('#compressionTargetEnabled').checked,compress=workspaceMode==='compress';
 $('#compressionTargetFields').hidden=!enabled;$('#compressionTarget').disabled=!compress||!enabled;$('#compressionUnit').disabled=!compress||!enabled;
 $('#compressionStrength').disabled=!compress||enabled;
 $('#compressionQualityNote').textContent=enabled?translateUI('الجودة تتحدد تلقائيًا للوصول للحجم المطلوب.'):translateUI('النسبة تضبط جودة الضغط؛ مقدار التوفير يعتمد على الملف.');
}
function renderCompressionRange(){
 const range=$('#compressionStrength'),value=Number(range.value);
 range.style.setProperty('--range-fill',((value-Number(range.min))/(Number(range.max)-Number(range.min))*100)+'%');
 $('#compressionPercent').replaceChildren(document.createTextNode(String(value)),node('span','%'));
 range.setAttribute('aria-valuetext',value+'%');
}
$('#compressionStrength').addEventListener('input',()=>{renderCompressionRange();scheduleCompressionEstimate();});
$('#compressionTargetEnabled').addEventListener('change',()=>{syncCompressionControls();scheduleCompressionEstimate();});
$('#compressionUnit').addEventListener('change',()=>{const kb=$('#compressionUnit').value==='1024';$('#compressionTarget').min=kb?'1':'0.001';$('#compressionTarget').max=kb?'65536':'64';scheduleCompressionEstimate();});
for(const id of ['compressionTarget','compressionWidth','compressionHeight'])$('#'+id).addEventListener('input',scheduleCompressionEstimate);
let estimateTimer,estimateWanted=null,estimateRunning=false,estimateCache=new Map();
function showCompressionEstimate(state,data){
 const box=$('#compressionEstimate'),numbers=$('#compressionEstimateNumbers');box.setAttribute('aria-busy',state==='loading'?'true':'false');numbers.hidden=state!=='ready';
 $('#compressionEstimateLabel').textContent=data?.mode==='target'?translateUI('الحجم المستهدف'):translateUI('الحجم المتوقع · تقريبي');
 if(state!=='ready'){
  $('#compressionEstimateSaving').textContent={empty:translateUI('اختر ملفاتك عشان تشوف التقدير.'),loading:translateUI('جارٍ حساب الحجم المتوقع…'),invalid:translateUI('أكمل الإعدادات عشان يظهر التقدير.'),unavailable:translateUI('التقدير غير متاح؛ تقدر تضغط الملفات مباشرة.')}[state];return;
 }
 $('#compressionBefore').textContent=size(data.before);
 $('#compressionAfter').textContent=data.low===data.high?size(data.high):size(data.low)+' – '+size(data.high);
 const low=Math.max(0,Math.floor((1-data.high/data.before)*100)),high=Math.max(low,Math.ceil((1-data.low/data.before)*100));
 $('#compressionEstimateSaving').textContent=data.mode==='target'?translateUI('بنحاول نوصل لهالحجم؛ حسب إمكانية الضغط.'):data.low>=data.before?translateUI('قد يكون التوفير محدود لهالملف.'):data.high>data.before?translateUI('الأبعاد المطلوبة ممكن تزيد الحجم.'):translateUI('توفير تقريبي ')+(low===high?low:low+'–'+high)+'%';
}
function scheduleCompressionEstimate(){
 if(workspaceMode!=='compress') {clearTimeout(estimateTimer);estimateWanted=null;return;}
 const engine=config?.tools.find(tool=>tool.id==='compress');
 if(!files.length||uploading||files.some(file=>!file.meta||file.error||!engine?.inputs.includes(file.meta.format))){clearTimeout(estimateTimer);estimateWanted=null;showCompressionEstimate('empty');return;}
 if([...$('#compressionControls').querySelectorAll('input')].some(input=>!input.disabled&&!input.validity.valid)){clearTimeout(estimateTimer);estimateWanted=null;showCompressionEstimate('invalid');return;}
 const request={files:files.map(file=>file.meta.id),options:compressionOptions()},key=JSON.stringify(request);
 if(estimateWanted?.key===key)return;
 estimateWanted={key,request};clearTimeout(estimateTimer);
 if(estimateCache.has(key)){showCompressionEstimate('ready',estimateCache.get(key));return;}
 showCompressionEstimate('loading');estimateTimer=setTimeout(runCompressionEstimate,350);
}
async function runCompressionEstimate(){
 if(estimateRunning||!estimateWanted)return;
 const wanted=estimateWanted;estimateRunning=true;
 try{
  const data=await api('/api/compression-estimate',wanted.request);
  if(data.available){if(estimateCache.size>=24)estimateCache.delete(estimateCache.keys().next().value);estimateCache.set(wanted.key,data);}
  if(estimateWanted?.key===wanted.key)showCompressionEstimate(data.available?'ready':'unavailable',data);
 }catch{if(estimateWanted?.key===wanted.key)showCompressionEstimate('unavailable');}
 finally{estimateRunning=false;if(estimateWanted&&estimateWanted.key!==wanted.key){if(estimateCache.has(estimateWanted.key))showCompressionEstimate('ready',estimateCache.get(estimateWanted.key));else estimateTimer=setTimeout(runCompressionEstimate,100);}}
}
renderCompressionRange();

function releaseFilePreview(file){if(file.thumbnail){URL.revokeObjectURL(file.thumbnail);file.thumbnail=null;}}
function fileMedia(file){
 const fallback=()=>node('span',(file.meta?.format||'...').toUpperCase(),'file-type');
 if(!file.thumbnail||file.thumbnailFailed)return fallback();
 const image=node('img',undefined,'file-thumbnail');image.alt='';image.src=file.thumbnail;image.decoding='async';
 image.addEventListener('error',()=>{file.thumbnailFailed=true;releaseFilePreview(file);image.replaceWith(fallback());},{once:true});return image;
}
window.addEventListener('pagehide',()=>files.forEach(releaseFilePreview),{once:true});
function renderFiles(){const list=$('#fileList');list.replaceChildren();files.forEach((f,i)=>{const row=node('li',undefined,'file-row');row.append(fileMedia(f));const info=node('div',undefined,'file-info');info.append(node('div',f.name,'file-name'));if(f.error)info.append(node('div',f.error,'file-error'));else info.append(node('div',f.meta?`${size(f.meta.size)}${f.meta.pages?' · '+f.meta.pages+translateUI(' صفحة'):''}${f.meta.width?' · '+f.meta.width+' × '+f.meta.height:''}`:translateUI('جارٍ فحص الملف…'),'file-meta'));row.append(info);const buttons=node('div',undefined,'file-actions');for(const [title,ico,fn,disabled] of [[translateUI('تحريك للأعلى'),'up',()=>{[files[i-1],files[i]]=[files[i],files[i-1]];renderFiles();},i===0],[translateUI('تحريك للأسفل'),'down',()=>{[files[i+1],files[i]]=[files[i],files[i+1]];renderFiles();},i===files.length-1],[translateUI('إزالة الملف'),'close',()=>{releaseFilePreview(f);files.splice(i,1);renderFiles();renderToolOptions();},false]]){const btn=action('',fn,'icon-button');btn.innerHTML=icon(ico);btn.setAttribute('aria-label',title+' '+f.name);btn.title=title;btn.disabled=disabled||!f.meta&&!f.error;buttons.append(btn);}row.append(buttons);list.append(row);});$('#dropzone').classList.toggle('compact',files.length>0);$('#selectionToolbar').hidden=!files.length;$('#clearSelection').hidden=!files.length;$('#emptyFoot').hidden=false;$('#fileSummary').textContent=("" + String(files.length) + translateUI(" ملفات · ") + String(size(files.reduce((s,f)=>s+(f.meta?.size||0),0))) + "");updateButton();}
async function addFiles(incoming){const batch=[...incoming];if(files.length+batch.length>30){toast(translateUI('وصلت للحد المسموح. قلّل عدد الملفات وحاول مرة ثانية.'),true);return;}for(const file of batch){const item={name:file.name};files.push(item);uploading++;renderFiles();try{if(file.size>64*1048576){toast(translateUI('حجم الملف أكبر من المسموح. قلّل حجمه وحاول مرة ثانية.'),true);throw new Error(translateUI('حجم الملف أكبر من المسموح. قلّل حجمه وحاول مرة ثانية.'));}const r=await fetch('/api/files',{method:'POST',headers:{'X-Muhawwil-Token':config.token,'X-Filename':encodeURIComponent(file.name),'Content-Type':'application/octet-stream'},body:file});const meta=await r.json();if(!r.ok)throw new Error(meta.error||translateUI('تعذر قراءة الملف.'));item.meta=meta;if(['png','jpg','jpeg','webp','avif','bmp','gif'].includes(meta.format))item.thumbnail=URL.createObjectURL(file);}catch(e){item.error=e.message;}finally{uploading--;renderFiles();renderToolOptions();}}announce((translateUI("تمت إضافة ") + String(batch.length) + translateUI(" ملفات.")));}
$('#fileInput').addEventListener('change',e=>{addFiles(e.target.files);e.target.value='';});$('#folderInput').addEventListener('change',e=>{addFiles(e.target.files);e.target.value='';});
$('#clearSelection').addEventListener('click',()=>{if(uploading)return;files.forEach(releaseFilePreview);files=[];manualTool=false;renderFiles();renderToolOptions();});
for(const type of ['dragenter','dragover'])$('#dropzone').addEventListener(type,e=>{e.preventDefault();$('#dropzone').classList.add('dragover');});
for(const type of ['dragleave','drop'])$('#dropzone').addEventListener(type,e=>{e.preventDefault();$('#dropzone').classList.remove('dragover');});
$('#dropzone').addEventListener('drop',e=>{if(config)addFiles(e.dataTransfer.files);});
document.addEventListener('dragover',e=>e.preventDefault());document.addEventListener('drop',e=>e.preventDefault());
$('#convertForm').addEventListener('submit',async e=>{e.preventDefault();const compress=workspaceMode==='compress',button=$(compress?'#compressBtn':'#convertBtn');if(button.disabled)return;submitting=true;updateButton();try{await api('/api/jobs',{files:files.map(f=>f.meta.id),tool:compress?'compress':selectedTool,format:compress?'auto':$('#formatSelect').value,options:compress?compressionOptions():options()});toast(compress?translateUI('أُضيفت مهمة الضغط. تقدر تتابع ملفاتك.'):translateUI('أُضيفت المهمة. يمكنك متابعة ملفات أخرى أثناء التحويل.'));await pollJobs();showView('activity');}catch(err){toast(err.message,true);}finally{submitting=false;updateButton();}});
function activityNumber(value){return new Intl.NumberFormat(localeTag()).format(value||0);}
function activityText(id,text){const el=$(id);if(el.textContent!==text)el.textContent=text;}
async function openJobResult(job,index=0){try{const result=await desktopApi().open_operation_result(job.id,index);if(!result.ok)throw new Error(result.error);}catch(e){toast(e.message,true);}}
async function pollJobs(){
 if(!config||pollingJobs||resettingActivity)return;pollingJobs=true;const version=activityVersion;
 try{
  const data=await api('/api/activity'),jobs=data.jobs,summary=data.summary,snapshot=JSON.stringify(data);
  if(version!==activityVersion||snapshot===jobSnapshot)return;jobSnapshot=snapshot;activityTotal=summary.total;
  activityText('#jobCount',activityNumber(summary.completed));$('#jobCount').setAttribute('aria-label',activityNumber(summary.completed)+translateUI(' عملية مكتملة'));
  for(const [id,key] of [['statCompleted','completed'],['statActive','active'],['statFailed','failed'],['statCancelled','cancelled']])activityText('#'+id,activityNumber(summary[key]));
  activityText('#activityNote',summary.total>jobs.length?translateUI('عرض آخر ')+activityNumber(jobs.length)+translateUI(' عملية؛ الأعداد تشمل كل العمليات.'):'');
  activeOperations=summary.active;$('#jobsEmpty').hidden=jobs.length>0;$('#clearRuntime').disabled=activeOperations>0||uploading>0||submitting;$('#resetActivity').disabled=!activityTotal||activeOperations>0||submitting||resettingActivity;
  const list=$('#jobsList'),focused=document.activeElement?.dataset.jobFocus;list.replaceChildren();
  for(const job of jobs.toReversed()){
   const card=node('article',undefined,'job-card'),header=node('div',undefined,'job-header'),desc=node('div');card.dataset.operation=job.id;
   desc.append(node('h3',job.label||job.format.toUpperCase()));
   const inputNames=node('p',(job.inputNames||[]).join(appLanguage==='en'?', ':'، '),'operation-inputs');inputNames.title=inputNames.textContent;desc.append(inputNames);
   const counts=activityNumber(job.count)+translateUI(' عنصر')+(job.state==='completed'?' · '+activityNumber(job.resultCount)+translateUI(' نتيجة'):'');
   desc.append(node('small',counts+(job.source==='wheel'?translateUI(' · العجلة'):'')));
   const state=job.cancelRequested&&['queued','running'].includes(job.state)?translateUI('جارٍ الإلغاء'):{queued:translateUI('في الانتظار'),running:translateUI('جارٍ التحويل'),completed:translateUI('مكتملة'),failed:translateUI('تعذّرت'),cancelled:translateUI('ملغاة')}[job.state];
   header.append(desc,node('span',state,'state-badge '+job.state));card.append(header);
   if(['queued','running'].includes(job.state)){
    const row=node('div',undefined,'job-progress'),progress=node('progress');progress.max=100;progress.value=job.progress;progress.setAttribute('aria-label',translateUI('تقدم التحويل'));
    const percent=node('span',job.progress+'%');percent.dir='ltr';row.append(progress,percent);card.append(row);
    if(job.message)card.append(node('p',job.message,'field-note'));
    const cancel=action(job.cancelRequested?translateUI('جارٍ الإلغاء…'):translateUI('إلغاء العملية'),async()=>{try{await api(`/api/jobs/${job.id}/cancel`,{});await pollJobs();}catch(e){toast(e.message,true);}},'text-button danger-text');
    cancel.disabled=!!job.cancelRequested;cancel.dataset.jobFocus=job.id+'-cancel';card.append(cancel);
   }
   if(job.state==='failed')card.append(node('p',job.message||translateUI('تعذّر التحويل.'),'job-note'));
   if(job.state==='cancelled'&&job.message&&!job.cancelRequested)card.append(node('p',job.message,'field-note'));
   if(job.state==='completed'){
    const actions=node('div',undefined,'job-actions');
    if(job.cacheAvailable){
     if(job.preview)actions.append(action(translateUI('معاينة'),()=>{const im=node('img');im.src=`/api/jobs/${job.id}/preview`;im.alt=translateUI('معاينة ')+job.label;openDialog(translateUI('معاينة النتيجة'),im);},'button'));
    }
    if(job.savedPaths?.length){
     actions.append(action(translateUI('فتح الملف'),()=>openJobResult(job),'button'));
     card.append(node('p',translateUI('تم الحفظ في: ')+job.savedPaths.join(appLanguage==='en'?', ':'، '),'saved-directory'));
    }else if(!job.cacheAvailable)card.append(node('p',translateUI('نسخة العمل غير موجودة. بيانات العملية باقية في السجل.'),'field-note'));
    actions.querySelectorAll('button,a').forEach((el,index)=>el.dataset.jobFocus=job.id+'-action-'+index);card.append(actions);
    const results=node('div',undefined,'result-list');
    for(const [index,result] of job.results.entries()){
     const row=node('div',undefined,'result-row');row.append(node('span',result.name),node('small',size(result.size)));
     if(job.savedPaths?.[index]&&job.results.length>1)row.append(action(translateUI('فتح'),()=>openJobResult(job,index),'text-button'));
     results.append(row);
    }
    card.append(results);for(const note of job.notes||[])card.append(node('p',note,'job-note'));
    if(!notified.has(job.id)){notified.add(job.id);if(jobsLoaded)announce(job.label===translateUI('ضغط الملفات')?translateUI('اكتمل ضغط الملفات.'):job.label===translateUI('تحرير الصور')?translateUI('اكتمل تحرير الصورة.'):appLanguage==='en'?job.label+' completed.':translateUI('اكتملت ')+job.label+'.');}
   }
   list.append(card);
  }
  jobsLoaded=true;
  if(focused)document.querySelector(`[data-job-focus="${CSS.escape(focused)}"]`)?.focus();
 }catch(e){if(!document.hidden)console.warn('Local activity is temporarily unavailable.');}
 finally{pollingJobs=false;}
}
function openDialog(title,...content){$('#dialogTitle').textContent=title;$('#dialogBody').replaceChildren(...content);$('#dialog').showModal();}
$('#closeDialog').addEventListener('click',()=>$('#dialog').close());$('#dialog').addEventListener('click',e=>{if(e.target===$('#dialog')){const r=e.target.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)e.target.close();}});
$('#historyBtn').addEventListener('click',()=>showView('activity'));
$('#helpBtn').addEventListener('click',()=>{
 const body=node('div',undefined,'usage-guide');body.append(node('p',translateUI('خطوات بسيطة، وملفاتك جاهزة.'),'guide-intro'));
 const steps=node('ol',undefined,'guide-steps');
 const items=[
  ['upload',translateUI('اختر ملفاتك'),translateUI('اسحبها إلى البرنامج أو اضغط اختيار الملفات. تقدر تضيف أكثر من ملف مع بعض.')],
  ['swap',translateUI('حوّل للصيغة اللي تحتاجها'),translateUI('اختر الصيغة المطلوبة، ثم اضغط حوّل الملفات. الخيارات المناسبة تظهر حسب نوع الملف.')],
  ['compress',translateUI('حجم أصغر، بخطوة واحدة'),translateUI('من ضغط الملفات، حرّك شريط النسبة وشوف الحجم المتوقع قبل ما تبدأ.')],
  ['edit',translateUI('تعديل الصورة'),translateUI('من تحرير الصور، قصّها بالنسب اللي تحتاجها وعدّل الإضاءة والألوان بخفة. احفظ نسخة جديدة والأصل يبقى.')],
  ['video',translateUI('تعديل الفيديو'),translateUI('قصّ اللقطات ورتّبها وغيّر سرعتها. قسّم الفيديو عند المؤشر، واضبط صوت كل لقطة: عادي أو مكتوم أو مخصص. احفظها مدموجة أو كأجزاء.')],
  ['folder',translateUI('كل نتائجك بمكان واحد'),translateUI('تابع النتائج من عمليات التحويل، وارجع لملفاتك من سجل الملفات. مجلد الحفظ تغيّره من الإعدادات.')],
  ['keyboard',translateUI('حوّل أسرع بالعجلة'),null],
 ];
 for(const [symbol,title,description] of items){
  const row=node('li'),mark=node('span',undefined,'guide-icon');mark.innerHTML=icon(symbol);
  const content=node('div');content.append(node('h3',title));
  const text=node('p',description||'');
  if(!description){const shortcut=node('kbd',typeof wheelShortcut==='string'?wheelShortcut:translateUI('اختصار العجلة'));shortcut.dir='ltr';text.append(document.createTextNode(translateUI('حدّد ملفًا أو مجلدًا، ثم اضغط مطولًا على ')),shortcut,document.createTextNode(translateUI(' لإظهار القائمة.')));}
  content.append(text);row.append(mark,content);steps.append(row);
 }
 body.append(steps);
 const privacy=node('div',undefined,'guide-privacy'),check=node('span');check.innerHTML=icon('shield');privacy.append(check,node('p',translateUI('ملفاتك محفوظة، وكل شيء يصير داخل جهازك. الحذف باختيارك.')));
 const support=node('p',undefined,'guide-support'),heart=node('span');heart.innerHTML=icon('heart');const message=node('span');const smile=node('bdi',':)');smile.dir='ltr';message.append(document.createTextNode(translateUI('استخدامك للبرنامج يساعدني! ')),smile);support.append(heart,message);
 body.append(privacy,support);openDialog(translateUI('دليل الاستخدام'),body);
});
$('#capabilitiesBtn').addEventListener('click',()=>{const body=node('div');for(const t of config.tools){const row=node('div',undefined,'support-row');const left=node('div');left.append(node('strong',t.label),node('small',t.id==='compress'?translateUI('صور · فيديو · صوت · PDF'):t.inputs.join(', ').toUpperCase()+' → '+t.outputs.join(', ').toUpperCase()));row.append(left,node('span',translateUI('متاحة'),'state-badge completed'));body.append(row);}body.append(node('h3',translateUI('إضافات تحتاج تجهيزًا')));for(const item of config.optional.filter(t=>!t.available)){const row=node('div',undefined,'support-row');const left=node('div');left.append(node('strong',item.name),node('small',translateUI('تحتاج: ')+item.requirement));row.append(left,node('span',translateUI('غير مفعلة'),'state-badge'));body.append(row);}openDialog(translateUI('قدرات هذه النسخة'),body);});
$('#resetActivity').addEventListener('click',()=>{
 const body=node('div');body.append(node('p',translateUI('ملفاتك وسجلّك بيبقون.')));
 const actions=node('div',undefined,'dialog-actions');const confirm=action(translateUI('تصفير عمليات التحويل'),async()=>{
  confirm.disabled=true;resettingActivity=true;activityVersion++;updateButton();
  try{
   await api('/api/activity/reset',{});activityVersion++;jobSnapshot='';jobsLoaded=false;notified.clear();$('#dialog').close();toast(translateUI('تم تصفير عمليات التحويل.'));
  }catch(e){toast(e.message,true);}
  finally{resettingActivity=false;confirm.disabled=false;updateButton();await pollJobs();}
 },'button primary');actions.append(confirm,action(translateUI('تراجع'),()=>$('#dialog').close(),'button'));body.append(actions);openDialog(translateUI('تصفير عمليات التحويل؟'),body);
});
$('#clearRuntime').addEventListener('click',()=>{
 const body=node('div');body.append(node('p',translateUI('ملفاتك وسجلّك بيبقون.')));
 const actions=node('div',undefined,'dialog-actions');const confirm=action(translateUI('تنظيف الملفات المؤقتة'),async()=>{
  confirm.disabled=true;try{await api('/api/clear',{});files=[];manualTool=false;renderFiles();renderToolOptions();await pollJobs();$('#dialog').close();toast(translateUI('تم تنظيف الملفات المؤقتة.'));}catch(e){toast(e.message,true);}finally{confirm.disabled=false;}
 },'button primary');actions.append(confirm,action(translateUI('تراجع'),()=>$('#dialog').close(),'button'));body.append(actions);openDialog(translateUI('تنظيف الملفات المؤقتة؟'),body);
});
async function previewTable(){try{const data=await api('/api/preview-table',{id:files[0].meta.id,options:options()});const wrap=node('div',undefined,'table-wrap');const table=node('table');for(const [i,row] of data.rows.entries()){const tr=node('tr');for(const value of row)tr.append(node(i===0?'th':'td',String(value??'')));table.append(tr);}wrap.append(table);openDialog((translateUI("معاينة الجدول — ") + String(data.count) + translateUI(" صف")),wrap);}catch(e){toast(e.message,true);}}
async function init(){try{config=await api('/api/config');renderCategories();renderToolOptions();renderFiles();await pollJobs();setInterval(pollJobs,1200);}catch(e){$('#toolDescription').textContent=translateUI('تعذّر الاتصال بالخدمة المحلية. شغّل مُحوّل ثم أعد تحميل الصفحة.');toast(e.message,true);}}
init();
