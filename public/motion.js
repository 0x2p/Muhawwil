'use strict';
(()=>{
 const g=window.gsap;if(!g)return;
 const media=g.matchMedia();let keyboard=false,viewContext;const pressed=new Set(),targets=new Set();
 const reduced=()=>matchMedia('(prefers-reduced-motion: reduce)').matches;
 const onKey=()=>{keyboard=true;};const onPointer=()=>{keyboard=false;};
 document.addEventListener('keydown',onKey,true);document.addEventListener('pointerdown',onPointer,true);
 // Open ready. Only pointer-led changes of context get a short crossfade.
 function changeView(){
  viewContext?.revert();if(keyboard||reduced())return;
  viewContext=g.context(()=>{
   const targets=[...document.querySelectorAll('.conversion-view,#preferences,#archiveView,#imageEditorView,#videoEditorView,#jobsSection')].filter(el=>el.getClientRects().length);
   if(!targets.length)return;
   g.fromTo(targets,{opacity:.65},{opacity:1,duration:.12,ease:'power2.out',clearProps:'opacity'});
  });
 }
 document.addEventListener('muhawwil:view',changeView);
 media.add('(prefers-reduced-motion: no-preference)',()=>{
  function press(event){const el=event.target.closest('button,.button');if(event.button!==0||!el||el.disabled||(el.closest('.video-timeline')&&el.id!=='videoSplit'))return;pressed.add(el);targets.add(el);g.to(el,{scale:.97,duration:.08,ease:'power2.out',overwrite:true});}
  function release(){for(const el of pressed)g.to(el,{scale:1,duration:.13,ease:'power2.out',overwrite:true,clearProps:'transform'});pressed.clear();}
  document.addEventListener('pointerdown',press);document.addEventListener('pointerup',release);document.addEventListener('pointercancel',release);window.addEventListener('blur',release);
  return()=>{document.removeEventListener('pointerdown',press);document.removeEventListener('pointerup',release);document.removeEventListener('pointercancel',release);window.removeEventListener('blur',release);g.killTweensOf([...targets]);g.set([...targets],{clearProps:'transform'});pressed.clear();targets.clear();viewContext?.revert();};
 });
 const dialog=document.querySelector('#dialog');
 const observer=new MutationObserver(()=>{
  g.killTweensOf(dialog);g.set(dialog,{clearProps:'transform,opacity'});if(dialog.open&&!keyboard&&!reduced())g.fromTo(dialog,{opacity:0,y:6,scale:.985},{opacity:1,y:0,scale:1,duration:.18,ease:'power2.out',clearProps:'transform,opacity'});
 });
 observer.observe(dialog,{attributes:true,attributeFilter:['open']});
 window.addEventListener('pagehide',()=>{media.revert();viewContext?.revert();observer.disconnect();g.killTweensOf(dialog);document.removeEventListener('keydown',onKey,true);document.removeEventListener('pointerdown',onPointer,true);document.removeEventListener('muhawwil:view',changeView);},{once:true});
})();
