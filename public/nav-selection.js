'use strict';
(()=>{
 const sidebar=document.querySelector('#appSidebar'),inner=sidebar?.querySelector('.sidebar-inner'),indicator=document.querySelector('#sidebarSelection');
 if(!sidebar||!inner||!indicator)return;
 const g=window.gsap,reduce=matchMedia('(prefers-reduced-motion: reduce)');
 let selectionTween=null,layoutTween=null,layoutMoving=false,intendedCollapsed=document.body.classList.contains('sidebar-collapsed'),ignoreNextResize=false,pointerNavigation=false,ready=false;
 const onPointer=()=>{pointerNavigation=true;},onKey=()=>{pointerNavigation=false;};

 function selectedButton(){
  return [...sidebar.querySelectorAll('.nav-item[aria-current="page"]')].find(button=>!button.closest('#categories')&&button.getClientRects().length);
 }
 function selectionBox(collapsed=intendedCollapsed){
  const button=selectedButton();if(!button)return null;
  const previous=document.body.classList.contains('sidebar-collapsed');
  if(previous!==collapsed)document.body.classList.toggle('sidebar-collapsed',collapsed);
  try{
   // Read untransformed layout coordinates: button press feedback must not move the highlight.
   let x=0,y=0,parent=button;
   while(parent&&parent!==inner){x+=parent.offsetLeft;y+=parent.offsetTop;parent=parent.offsetParent;}
   if(parent!==inner)return null;
   return {x,y,width:button.offsetWidth,height:button.offsetHeight,id:button.id};
  }finally{
   if(previous!==collapsed)document.body.classList.toggle('sidebar-collapsed',previous);
  }
 }
 function stopSelection(){selectionTween?.kill();selectionTween=null;delete indicator.dataset.moving;}
 function setBox(box){
  if(g)g.set(indicator,{x:box.x,width:box.width,height:box.height});
  else{indicator.style.left=box.x+'px';indicator.style.width=box.width+'px';indicator.style.height=box.height+'px';}
 }
 function syncSelection(animate=false,preserveMotion=false){
  const box=selectionBox();if(!box)return;
  if(!layoutMoving)setBox(box);
  indicator.dataset.target=box.id;
  if(!g){indicator.style.transform=`translateY(${box.y}px)`;}
  else if(preserveMotion&&selectionTween?.isActive()&&window.motionAllowed()){/* Keep an in-flight vertical move during sidebar resizing. */}
  else{
   const current=Number(g.getProperty(indicator,'y'))||0;
   stopSelection();
   if(animate&&ready&&window.motionAllowed()&&Math.abs(current-box.y)>.5){
    indicator.dataset.moving='true';
    selectionTween=g.to(indicator,{y:box.y,duration:.32,ease:'power2.inOut',overwrite:'auto',onComplete:()=>{selectionTween=null;delete indicator.dataset.moving;}});
   }else g.set(indicator,{y:box.y});
  }
  indicator.style.visibility='visible';sidebar.classList.add('selection-ready');ready=true;
 }
 function onView(){syncSelection(true);}
 function onSidebar(event){
  const {collapsed,animate,phase}=event.detail;intendedCollapsed=collapsed;
  layoutTween?.kill();layoutTween=null;
  if(phase==='start'){
   const box=selectionBox(collapsed);if(!box)return;
   layoutMoving=Boolean(animate&&g&&window.motionAllowed());
   if(layoutMoving)layoutTween=g.to(indicator,{x:box.x,width:box.width,height:box.height,duration:.36,ease:'power3.inOut',overwrite:'auto'});
   else syncSelection(false,true);
  }else{
   layoutMoving=false;syncSelection(false,true);
   // app-design emits one synthetic resize after settling the sidebar, for the editors.
   ignoreNextResize=true;
  }
 }
 function onResize(){if(ignoreNextResize){ignoreNextResize=false;return;}syncSelection(false);}
 function onReduced(){stopSelection();layoutTween?.kill();layoutTween=null;layoutMoving=false;syncSelection(false);}
 document.addEventListener('pointerdown',onPointer,true);
 document.addEventListener('keydown',onKey,true);
 document.addEventListener('muhawwil:view',onView);
 document.addEventListener('muhawwil:sidebar',onSidebar);
 window.addEventListener('resize',onResize);reduce.addEventListener('change',onReduced);
 syncSelection(false);document.fonts.ready.then(()=>syncSelection(false,true));
 window.addEventListener('pagehide',()=>{
  stopSelection();layoutTween?.kill();
  document.removeEventListener('pointerdown',onPointer,true);document.removeEventListener('keydown',onKey,true);
  document.removeEventListener('muhawwil:view',onView);document.removeEventListener('muhawwil:sidebar',onSidebar);
  window.removeEventListener('resize',onResize);reduce.removeEventListener('change',onReduced);
 },{once:true});
})();
