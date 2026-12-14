'use strict';
(()=>{
 const sidebar=document.querySelector('#appSidebar'),shell=document.querySelector('.app-shell'),toggle=document.querySelector('#sidebarToggle'),tip=document.querySelector('#navigationTooltip');
 const labels=[...sidebar.querySelectorAll('.nav-label,.nav-caption,.count,.shortcut-key')],lockup=sidebar.querySelector('.brand-lockup'),symbol=sidebar.querySelector('.brand-compact');
 const reduce=matchMedia('(prefers-reduced-motion: reduce)');
 let collapsed=false,timeline=null,tooltipTimer,tooltipTarget=null;
 try{collapsed=localStorage.getItem('muhawwil-sidebar-collapsed')==='true';}catch{}
 function hideTooltip(){clearTimeout(tooltipTimer);tip.hidden=true;tooltipTarget=null;}
 function settle(){
  timeline?.kill();timeline=null;
  for(const node of [symbol,lockup])node.style.transform='';
  sidebar.style.width=collapsed?'72px':'216px';shell.style.marginRight=collapsed?'84px':'228px';
  labels.forEach(el=>{el.style.opacity='';el.style.visibility='';});lockup.style.opacity='';lockup.style.visibility='';symbol.style.opacity='';
  sidebar.style.willChange='';shell.style.willChange='';delete document.body.dataset.sidebarAnimating;
  document.body.classList.toggle('sidebar-collapsed',collapsed);
  // Canvas previews depend on the available width; refresh once at the settled layout.
  document.dispatchEvent(new CustomEvent('muhawwil:sidebar',{detail:{collapsed,animate:false,phase:'end'}}));
  window.dispatchEvent(new Event('resize'));
 }
 function setCollapsed(next,animate=true){
  hideTooltip();collapsed=next;timeline?.kill();
  toggle.setAttribute('aria-expanded',String(!collapsed));
  const label=collapsed?translateUI('توسيع القائمة'):translateUI('تصغير القائمة');toggle.setAttribute('aria-label',label);toggle.title=label;
  try{localStorage.setItem('muhawwil-sidebar-collapsed',String(collapsed));}catch{}
  const moving=animate&&window.motionAllowed()&&Boolean(window.gsap);
  document.dispatchEvent(new CustomEvent('muhawwil:sidebar',{detail:{collapsed,animate:moving,phase:'start'}}));
  if(!moving){settle();return;}
  // Small bounded layout tween: actual canvas space must resize, without scaling text.
  // One GSAP timeline, 360ms, reversible from current dimensions and no frame DOM reads.
  const labelOpacity=labels.map(el=>getComputedStyle(el).opacity),brandOpacity=getComputedStyle(lockup).opacity,markOpacity=getComputedStyle(symbol).opacity;
  document.body.dataset.sidebarAnimating='true';
  document.body.classList.remove('sidebar-collapsed');
  labels.forEach((el,index)=>{el.style.visibility='visible';el.style.opacity=labelOpacity[index];});lockup.style.visibility='visible';lockup.style.opacity=brandOpacity;symbol.style.opacity=markOpacity;
  const g=window.gsap;
  if(!symbol.style.transform&&collapsed)g.set(symbol,{scale:.72,rotation:-16});
  if(!lockup.style.transform&&!collapsed)g.set(lockup,{scale:.82,x:appLanguage==='en'?-9:9});
  timeline=g.timeline({defaults:{overwrite:'auto',ease:'power3.inOut'},onComplete:settle});
  timeline.to(sidebar,{width:collapsed?72:216,duration:.36},0)
   .to(shell,{marginRight:collapsed?84:228,duration:.36},0)
   .to(labels,{opacity:collapsed?0:1,duration:collapsed?.14:.19},collapsed?0:.14)
   .to(lockup,{opacity:collapsed?0:1,scale:collapsed?.82:1,x:collapsed?(appLanguage==='en'?-9:9):0,duration:.22,ease:'power2.out'},collapsed?0:.12)
   .to(symbol,{opacity:collapsed?1:0,scale:collapsed?1:.72,rotation:collapsed?0:-16,duration:.22,ease:'power2.out'},collapsed?.12:0);
 }
 toggle.addEventListener('click',()=>setCollapsed(!collapsed));
 function onReduced(){settle();}reduce.addEventListener('change',onReduced);
 document.querySelector('#brandHome').addEventListener('click',event=>{event.preventDefault();showView('convert');});
 function showTooltip(button,immediate=false){
  hideTooltip();if(!collapsed)return;tooltipTarget=button;
  tooltipTimer=setTimeout(()=>{
   if(tooltipTarget!==button||!collapsed)return;
   const rect=button.getBoundingClientRect();
   tip.textContent=button.getAttribute('aria-label');
   tip.style.right=(window.innerWidth-rect.left+12)+'px';tip.style.top=(rect.top+rect.height/2)+'px';tip.style.transform='translateY(-50%)';tip.hidden=false;
   button.setAttribute('aria-describedby','navigationTooltip');
  },immediate?0:300);
 }
 sidebar.querySelectorAll('.nav-item').forEach(button=>{
  button.addEventListener('pointerenter',()=>showTooltip(button));
  button.addEventListener('pointerleave',()=>{hideTooltip();button.removeAttribute('aria-describedby');});
  button.addEventListener('focus',()=>showTooltip(button,true));
  button.addEventListener('blur',()=>{hideTooltip();button.removeAttribute('aria-describedby');});
  button.addEventListener('click',hideTooltip);
 });
 document.addEventListener('keydown',event=>{if(event.key==='Escape')hideTooltip();});
 document.addEventListener('muhawwil:view',()=>{hideTooltip();window.scrollTo({top:0,behavior:'instant'});});
 document.fonts.ready.then(()=>document.documentElement.dataset.fontReady='true');
 setCollapsed(collapsed,false);
 window.addEventListener('pagehide',()=>{timeline?.kill();clearTimeout(tooltipTimer);reduce.removeEventListener('change',onReduced);},{once:true});
})();
