importScripts('/image-renderer.js');
self.onmessage=async event=>{
 let photo;
 try{
  const {source,state}=event.data;
  ImageRenderer.validate(state);photo=await createImageBitmap(source);
  const canvas=new OffscreenCanvas(1,1);ImageRenderer.render(canvas,photo,state,{createCanvas:(w,h)=>new OffscreenCanvas(w,h)});
  // The established local engine writes the chosen final format and persistent history.
  const blob=await canvas.convertToBlob({type:'image/png'});self.postMessage({blob});
 }catch(error){self.postMessage({error:error.message||'تعذّر تجهيز الصورة. قلّل أبعاد الإخراج وحاول مرة ثانية.'});}
 finally{photo?.close();}
};
