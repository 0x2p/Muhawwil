'use strict';
let desktopSettings,archiveEntries=[],wheelShortcut='Shift',archiveLoading=false,archiveRefreshQueued=false,archiveSnapshot='',archiveLoaded=false,archiveError=false,archiveSelecting=false,archiveDeleting=false,archiveVersion=0;
const archiveSelection=new Set();
function desktopApi(){if(!window.pywebview?.api)throw new Error(translateUI('افتح مُحوّل من ملف تشغيل البرنامج للوصول إلى الملفات.'));return window.pywebview.api;}
function updateWheelShortcutSummary(value){
 const key=document.querySelector('#sidebarWheelShortcut'),row=document.querySelector('#wheelShortcutSummary');
 if(!key||!row)return;
 const display=value.replaceAll('+',' + ');key.textContent=value;
 row.setAttribute('aria-label',translateUI('اختصار العجلة: ')+display+translateUI('، فتح الإعدادات'));row.title=translateUI('اختصار العجلة: ')+display;
}
document.querySelector('#wheelShortcutSummary').addEventListener('click',()=>document.querySelector('#settingsBtn').click());
function showView(view){
 if(typeof view==='boolean')view=view?'settings':'convert';
 document.querySelectorAll('.conversion-view').forEach(el=>el.hidden=!['convert','compress'].includes(view));
 document.querySelector('#imageEditorView').hidden=view!=='edit';
 document.querySelector('#videoEditorView').hidden=view!=='video';
 document.querySelector('#jobsSection').hidden=view!=='activity';
 document.querySelector('#preferences').hidden=view!=='settings';
 document.querySelector('#archiveView').hidden=view!=='history';
 for(const [id,name] of [['settingsBtn','settings'],['convertViewBtn','convert'],['compressViewBtn','compress'],['imageEditorBtn','edit'],['videoEditorBtn','video'],['archiveViewBtn','history'],['historyBtn','activity']]){
  const el=document.querySelector('#'+id);el.classList.toggle('active',view===name);
  if(view===name)el.setAttribute('aria-current','page');else el.removeAttribute('aria-current');
 }
 document.querySelector('#breadcrumb').textContent={settings:translateUI('الإعدادات'),convert:translateUI('تحويل الملفات'),compress:translateUI('ضغط الملفات'),edit:translateUI('تحرير الصور'),video:translateUI('تحرير الفيديو'),history:translateUI('سجل الملفات'),activity:translateUI('عمليات التحويل')}[view];
 document.body.dataset.view=view;setWorkspaceMode(view);
 document.dispatchEvent(new CustomEvent('muhawwil:view',{detail:view}));
}
document.querySelector('#settingsBtn').addEventListener('click',async()=>{showView('settings');try{desktopSettings=await desktopApi().get_settings();document.querySelector('#outputDirectory').value=desktopSettings.outputDirectory;setWheelShortcut(desktopSettings.wheelShortcut||'Shift');updateWheelShortcutSummary(desktopSettings.wheelShortcut||'Shift');updateStartupControl(desktopSettings);document.querySelector('#settingsStatus').textContent='';}catch(e){document.querySelector('#settingsStatus').textContent=e.message;}});
document.querySelector('#convertViewBtn').addEventListener('click',()=>showView('convert'));
document.querySelector('#compressViewBtn').addEventListener('click',()=>showView('compress'));
document.querySelector('#imageEditorBtn').addEventListener('click',()=>showView('edit'));
document.querySelector('#browseOutput').addEventListener('click',async()=>{try{const chosen=await desktopApi().choose_output_folder();if(chosen){document.querySelector('#outputDirectory').value=chosen;document.querySelector('#settingsStatus').textContent=translateUI('اضغط حفظ الإعدادات لتطبيق المجلد الجديد.');}}catch(e){document.querySelector('#settingsStatus').textContent=e.message;}});
document.querySelector('#savePreferences').addEventListener('click',async()=>{try{const result=await desktopApi().save_settings(document.querySelector('#outputDirectory').value,wheelShortcut,startupChange(),document.querySelector('#motionEnabled').checked);if(!result.ok)throw new Error(result.error);desktopSettings=result.settings;window.applyMotion(desktopSettings.motionEnabled);setWheelShortcut(desktopSettings.wheelShortcut);updateStartupControl(desktopSettings);updateWheelShortcutSummary(desktopSettings.wheelShortcut||'Shift');document.querySelector('#settingsStatus').textContent=translateUI('تم حفظ الإعدادات.');}catch(e){document.querySelector('#settingsStatus').textContent=e.message;}});
async function refreshArchive(manual=false){
 if(archiveDeleting){if(manual)archiveRefreshQueued=true;return;}
 if(archiveLoading){if(manual)archiveRefreshQueued=true;return;}
 archiveLoading=true;const version=archiveVersion;
 const button=document.querySelector('#refreshArchive'),status=document.querySelector('#historyStatus');
 const feedback=manual||!archiveLoaded;
 button.disabled=feedback;button.setAttribute('aria-busy','true');if(feedback)button.textContent=translateUI('جارٍ التحديث…');
 if(feedback)status.textContent=translateUI('جارٍ تحديث السجل…');
 try{
  const entries=await api('/api/history');
  if(version!==archiveVersion)return;
  if(!Array.isArray(entries))throw new Error(translateUI('تعذّر قراءة السجل.'));
  const snapshot=JSON.stringify(entries);
  if(!archiveLoaded||snapshot!==archiveSnapshot){archiveEntries=entries;renderArchive();archiveSnapshot=snapshot;}
  archiveLoaded=true;
  if(feedback)status.textContent=translateUI('تم تحديث السجل.');
  else if(archiveError)status.textContent='';
  archiveError=false;
 }catch(e){if(version===archiveVersion){archiveError=true;status.textContent=e.message||translateUI('تعذّر تحديث السجل. حاول مرة ثانية.');}}
 finally{
  archiveLoading=false;button.disabled=archiveDeleting;button.setAttribute('aria-busy','false');button.textContent=translateUI('تحديث السجل');updateArchiveActions();
  if(archiveRefreshQueued&&!archiveDeleting){archiveRefreshQueued=false;void refreshArchive(true);}
 }
}
function refreshVisibleArchive(){if(!document.hidden&&!document.querySelector('#archiveView').hidden)void refreshArchive();}

function visibleArchiveEntries(){
 const query=document.querySelector('#historySearch').value.trim().toLocaleLowerCase();
 return archiveEntries.filter(item=>[...(item.inputNames||[]),...(item.results||[]).map(result=>result.name),...(item.displayResults||[]).map(result=>result.name)].join(' ').toLocaleLowerCase().includes(query));
}
function updateArchiveActions(){
 const ids=new Set(archiveEntries.map(item=>item.id));for(const id of archiveSelection)if(!ids.has(id))archiveSelection.delete(id);
 document.querySelector('#selectArchive').disabled=!archiveEntries.length||archiveDeleting;
 document.querySelector('#selectArchive').textContent=archiveSelecting?translateUI('إلغاء التحديد'):translateUI('تحديد');
 document.querySelector('#selectArchive').setAttribute('aria-pressed',String(archiveSelecting));
 document.querySelector('#deleteAllArchive').disabled=!archiveEntries.length||archiveDeleting;
 document.querySelector('#archiveSelection').hidden=!archiveSelecting;
 document.querySelector('#deleteSelectedArchive').disabled=!archiveSelection.size||archiveDeleting;
 document.querySelector('#archiveSelectionCount').textContent=new Intl.NumberFormat(localeTag()).format(archiveSelection.size)+translateUI(' محدد');
 const visible=visibleArchiveEntries(),all=document.querySelector('#selectAllArchive');
 all.disabled=!visible.length||archiveDeleting;all.checked=visible.length>0&&visible.every(item=>archiveSelection.has(item.id));
 all.indeterminate=!all.checked&&visible.some(item=>archiveSelection.has(item.id));
}
function renderArchive(){
 const list=document.querySelector('#archiveList'),focused=document.activeElement?.dataset.archiveFocus;list.replaceChildren();updateArchiveActions();
 const entries=visibleArchiveEntries();
 if(!entries.length){list.append(node('p',document.querySelector('#historySearch').value.trim()?translateUI('لا توجد ملفات تطابق البحث.'):translateUI('لا توجد ملفات في السجل.'),'jobs-empty'));return;}
 for(const item of entries){
  const results=item.displayResults||[];
  const card=node('article',undefined,'job-card archive-card'),header=node('div',undefined,'job-header');card.dataset.historyId=item.id;card.classList.toggle('selected',archiveSelection.has(item.id));
  if(archiveSelecting){
   const label=node('label',undefined,'archive-check'),check=document.createElement('input');check.type='checkbox';check.checked=archiveSelection.has(item.id);check.disabled=archiveDeleting;
   check.setAttribute('aria-label',translateUI('تحديد ')+(results.map(result=>result.name).join(appLanguage==='en'?', ':'، ')||(item.inputNames||[]).join(appLanguage==='en'?', ':'، ')));check.dataset.archiveFocus=item.id+'-select';
   check.addEventListener('change',()=>{if(check.checked)archiveSelection.add(item.id);else archiveSelection.delete(item.id);card.classList.toggle('selected',check.checked);updateArchiveActions();});
   label.append(check);header.append(label);
  }
  header.append(node('h3',item.label||item.format?.toUpperCase()),node('small',new Date(item.completed*1000).toLocaleString(localeTag())));card.append(header);
  for(const result of results){
   const row=node('div',undefined,'history-result'),info=node('div');info.append(node('strong',result.name));
   if(result.path)info.append(node('small',result.path,'history-path'));
   row.append(info);
   if(result.path){
    const open=action(translateUI('فتح الملف'),async()=>{try{const response=await desktopApi().open_history_result(item.id,result.index);if(!response.ok)throw new Error(response.error);}catch(e){toast(e.message,true);}},'button');
    open.dataset.archiveFocus=item.id+'-'+result.index;row.append(open);
   }
   card.append(row);
  }
  if(!results.length)card.append(node('p',(item.inputNames||[]).join(appLanguage==='en'?', ':'، ')||item.label,'field-note'));
  list.append(card);
 }
 if(focused)list.querySelector(`[data-archive-focus="${CSS.escape(focused)}"]`)?.focus();
}
function confirmArchiveDelete(all=false){
 const ids=[...archiveSelection];if(archiveDeleting||(!all&&!ids.length))return;
 const body=node('div');body.append(node('p',translateUI('ملفاتك بتبقى في جهازك.')));
 const actions=node('div',undefined,'dialog-actions'),confirm=action(all?translateUI('حذف السجل كاملًا'):translateUI('حذف المحدد'),async()=>{
  archiveDeleting=true;archiveVersion++;confirm.disabled=true;document.querySelector('#refreshArchive').disabled=true;updateArchiveActions();
  try{
   await api('/api/history/delete',all?{all:true}:{ids});
   archiveVersion++;archiveEntries=all?[]:archiveEntries.filter(item=>!ids.includes(item.id));archiveSnapshot='';archiveSelecting=false;archiveSelection.clear();renderArchive();
   document.querySelector('#dialog').close();toast(all?translateUI('تم حذف السجل.'):translateUI('تم حذف المحدد من السجل.'));
  }catch(e){toast(e.message,true);}
  finally{archiveDeleting=false;confirm.disabled=false;document.querySelector('#refreshArchive').disabled=archiveLoading;updateArchiveActions();void refreshArchive(true);}
 },'button danger');confirm.id='confirmHistoryDelete';actions.append(confirm,action(translateUI('تراجع'),()=>document.querySelector('#dialog').close(),'button'));body.append(actions);
 openDialog(all?translateUI('حذف السجل كاملًا؟'):translateUI('حذف المحدد من السجل؟'),body);
}

document.querySelector('#archiveViewBtn').addEventListener('click',()=>{showView('history');refreshArchive();});
document.querySelector('#refreshArchive').addEventListener('click',()=>refreshArchive(true));
document.querySelector('#historySearch').addEventListener('input',renderArchive);
document.querySelector('#selectArchive').addEventListener('click',()=>{archiveSelecting=!archiveSelecting;if(!archiveSelecting)archiveSelection.clear();renderArchive();});
document.querySelector('#selectAllArchive').addEventListener('change',event=>{for(const item of visibleArchiveEntries()){if(event.target.checked)archiveSelection.add(item.id);else archiveSelection.delete(item.id);}renderArchive();});
document.querySelector('#deleteSelectedArchive').addEventListener('click',()=>confirmArchiveDelete(false));
document.querySelector('#deleteAllArchive').addEventListener('click',()=>confirmArchiveDelete(true));
setInterval(refreshVisibleArchive,1500);
window.addEventListener('focus',refreshVisibleArchive);
document.addEventListener('visibilitychange',refreshVisibleArchive);

// Record only while this focused control is listening; never capture ordinary app typing.
const shortcutRecorder=document.querySelector('#recordShortcut');
const shortcutHint=document.querySelector('#shortcutHint');
let shortcutRecording=false,shortcutCandidate=null;
function setWheelShortcut(value,message){
 wheelShortcut=value;shortcutRecording=false;shortcutCandidate=null;
 shortcutRecorder.classList.remove('recording');shortcutRecorder.setAttribute('aria-pressed','false');
 shortcutRecorder.setAttribute('aria-label',translateUI('اختصار العجلة الحالي: ')+value+translateUI('، تغيير الاختصار'));
 const key=document.createElement('kbd');key.dir='ltr';key.textContent=value.replaceAll('+',' + ');
 const label=document.createElement('span');label.textContent=translateUI('تغيير الاختصار');shortcutRecorder.replaceChildren(key,label);
 shortcutHint.textContent=message||translateUI('اضغط لتسجيل زر مثل F8 أو اختصار مثل Ctrl + Shift + K. اضغط Esc للإلغاء.');
 document.querySelector('#resetShortcut').disabled=value==='Shift';
}
function shortcutFromEvent(event){
 if(event.metaKey || event.isComposing || event.getModifierState?.('AltGraph'))return null;
 const modifiers=[];
 if(event.ctrlKey)modifiers.push('Ctrl');
 if(event.altKey)modifiers.push('Alt');
 if(event.shiftKey)modifiers.push('Shift');

 const {code,key,keyCode}=event;
 const modifier=/^(Shift|Control|Alt)(Left|Right)$/.test(code) ||
   ['Shift','Control','Alt'].includes(key) || [16,17,18].includes(keyCode);
 if(modifier)return modifiers.join('+')||null;

 // Prefer the physical key for Arabic layouts, then fall back to the Windows
 // key when WebView2 reports an empty or unidentified scan code.
 let primary='';
 if(/^Key[A-Z]$/.test(code))primary=code.slice(3);
 else if(/^Digit[0-9]$/.test(code))primary=code.slice(5);
 else if(/^F([1-9]|1[0-2])$/.test(code))primary=code;
 else if(code==='Space')primary='Space';
 else if(/^[a-z0-9]$/i.test(key))primary=key.toUpperCase();
 else if(/^F([1-9]|1[0-2])$/.test(key))primary=key;
 else if(key===' '||key==='Spacebar'||keyCode===32)primary='Space';
 else if(keyCode>=112&&keyCode<=123)primary='F'+(keyCode-111);
 else if(keyCode>=65&&keyCode<=90||keyCode>=48&&keyCode<=57)primary=String.fromCharCode(keyCode);
 return primary?[...modifiers,primary].join('+'):null;
}
shortcutRecorder.addEventListener('click',()=>{
 shortcutRecording=true;shortcutCandidate=null;shortcutRecorder.classList.add('recording');shortcutRecorder.setAttribute('aria-pressed','true');
 shortcutRecorder.focus();shortcutRecorder.textContent=translateUI('اضغط الاختصار الآن…');shortcutHint.textContent=translateUI('اضغط الزر المطلوب، أو مجموعة أزرار معًا. Esc للإلغاء.');
});
shortcutRecorder.addEventListener('keydown',event=>{
 if(!shortcutRecording)return;event.preventDefault();event.stopPropagation();if(event.repeat)return;
 if(event.key==='Escape'||event.code==='Escape'||event.keyCode===27){setWheelShortcut(wheelShortcut,translateUI('لم يتغير الاختصار.'));return;}
 shortcutCandidate=shortcutFromEvent(event);
 if(!shortcutCandidate){shortcutHint.textContent=translateUI('اختر حرفًا أو رقمًا أو F1–F12 أو Space، ويمكن إضافة Ctrl أو Alt أو Shift.');return;}
 if(shortcutCandidate.split('+').some(key=>!['Ctrl','Alt','Shift'].includes(key)))setWheelShortcut(shortcutCandidate,translateUI('اضغط حفظ الإعدادات لتطبيق الاختصار الجديد.'));
});
shortcutRecorder.addEventListener('keyup',event=>{
 if(!shortcutRecording)return;event.preventDefault();event.stopPropagation();
 if(shortcutCandidate && (['Shift','Control','Alt'].includes(event.key)||/^(Shift|Control|Alt)(Left|Right)$/.test(event.code)||[16,17,18].includes(event.keyCode)))setWheelShortcut(shortcutCandidate,translateUI('اضغط حفظ الإعدادات لتطبيق الاختصار الجديد.'));
});
shortcutRecorder.addEventListener('blur',()=>{if(shortcutRecording)setWheelShortcut(wheelShortcut,translateUI('لم يتغير الاختصار.'));});
document.querySelector('#resetShortcut').addEventListener('click',()=>setWheelShortcut('Shift',translateUI('اضغط حفظ الإعدادات لاستعادة Shift.')));
setWheelShortcut('Shift');

// Apply the page treatment once the desktop compositor has been configured.
let desktopThemeReady = false;
let confirmedTheme = {theme: currentTheme};

async function changeDesktopTheme(theme) {
 if (!window.pywebview?.api) {
  setTheme(theme);
  confirmedTheme = {theme};
  return;
 }
 appearanceTrigger.disabled = true;
 try {
  const result = await desktopApi().set_theme(theme);
  if (!result.ok) throw new Error(result.error);
  confirmedTheme = result;
 } catch (error) {
  toast(error.message, true);
 } finally {
  setTheme(confirmedTheme.theme);
  appearanceTrigger.disabled = false;
  appearanceTrigger.focus();
 }
}

for (const choice of appearanceChoices) {
 choice.addEventListener('click', () => {
  appearanceOptions.hidePopover();
  if (choice.dataset.themeChoice !== currentTheme) void changeDesktopTheme(choice.dataset.themeChoice);
 });
}
async function initializeDesktopTheme() {
 if (desktopThemeReady) return;
 desktopThemeReady = true;
 appearanceTrigger.disabled = true;
 try {
  const api = desktopApi();
  const saved = await api.get_appearance();
  if (saved.theme) {
   confirmedTheme = saved;
   setTheme(saved.theme);
  } else {
   await changeDesktopTheme(currentTheme);
  }
  const preferences = await api.get_settings();
  window.applyMotion(preferences.motionEnabled);
  if (!desktopSettings) updateWheelShortcutSummary(preferences.wheelShortcut || 'Shift');
 } catch (error) {
  toast(error.message, true);
 } finally {
  appearanceTrigger.disabled = false;
 }
}
window.addEventListener('pywebviewready', initializeDesktopTheme, {once: true});
if (window.pywebview?.api) initializeDesktopTheme();

document.querySelector('#videoEditorBtn').addEventListener('click',()=>showView('video'));
try {
 const lastView = sessionStorage.getItem('muhawwil-language-view');
 sessionStorage.removeItem('muhawwil-language-view');
 const nav = { convert:'convertViewBtn', compress:'compressViewBtn', edit:'imageEditorBtn', video:'videoEditorBtn',
   settings:'settingsBtn', history:'archiveViewBtn', activity:'historyBtn' }[lastView];
 if (nav) window.addEventListener('DOMContentLoaded', () => document.getElementById(nav)?.click(), {once:true});
} catch {}

function updateStartupControl(saved){
 document.querySelector('#motionEnabled').checked=saved.motionEnabled ?? !matchMedia('(prefers-reduced-motion: reduce)').matches;
 const control=document.querySelector('#startupEnabled');control.checked=Boolean(saved.startupEnabled);control.disabled=!saved.startupSupported;
 document.querySelector('#startupHint').textContent=saved.startupDisabledByWindows?translateUI('متوقف من Windows. فعّل الخيار واحفظ لتشغيله مع النظام.'):translateUI('يعمل بالخلفية. افتحه أو أغلقه من أيقونته عند الساعة.');
}
document.querySelector('#startupEnabled').addEventListener('change',()=>{document.querySelector('#settingsStatus').textContent=translateUI('اضغط حفظ الإعدادات لتطبيق بدء التشغيل.');});


const languageToggle = document.querySelector('#languageToggle');
const nextLanguage = appLanguage === 'en' ? 'ar' : 'en';
languageToggle.firstElementChild.textContent = nextLanguage === 'en' ? 'E' : 'ع';
const languageLabel = nextLanguage === 'en' ? 'التبديل إلى الإنجليزية' : 'Switch to Arabic';
languageToggle.title = languageLabel;
languageToggle.setAttribute('aria-label', languageLabel);
function enableLanguageToggle() { languageToggle.disabled = false; }
window.addEventListener('pywebviewready', enableLanguageToggle, {once:true});
if (window.pywebview?.api) enableLanguageToggle();
languageToggle.addEventListener('click', async () => {
 if (files.length || uploading || submitting ||
     document.body.dataset.photoInUse === 'true' || document.body.dataset.videoInUse === 'true') {
  toast(translateUI('احفظ شغلك أو أزل الملفات المختارة قبل تغيير اللغة.'), true);
  return;
 }
 languageToggle.disabled = true;
 try {
  const result = await desktopApi().set_language(nextLanguage);
  if (!result.ok) throw new Error(result.error);
  try { sessionStorage.setItem('muhawwil-language-view', document.body.dataset.view || 'convert'); } catch {}
  location.reload();
 } catch (error) {
  toast(error.message || translateUI('تعذّر تغيير لغة البرنامج. حاول مرة ثانية.'), true);
  languageToggle.disabled = false;
 }
});


function startupChange(){
 const control=document.querySelector('#startupEnabled');
 return control.disabled||control.checked===Boolean(desktopSettings?.startupEnabled)?null:control.checked;
}
