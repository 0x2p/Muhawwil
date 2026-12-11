
(async()=>{
 const report=document.getElementById('report'),tests=[],createCanvas=(w,h)=>{const c=document.createElement('canvas');c.width=w;c.height=h;return c;};
 const source=createCanvas(400,300),ctx=source.getContext('2d');ctx.fillStyle='#e02020';ctx.fillRect(0,0,200,300);ctx.fillStyle='#208040';ctx.fillRect(200,0,200,300);
 const asBlob=canvas=>new Promise(resolve=>canvas.toBlob(resolve,'image/png')),sourceBlob=await asBlob(source),photo=await createImageBitmap(sourceBlob);
 const base=()=>({crop:{x:0,y:0,w:1,h:1},adjustments:{exposure:0,contrast:100,saturation:100},output:{width:400,height:300},format:'png',ratio:'free'});
 const workerExport=state=>new Promise((resolve,reject)=>{const worker=new Worker('/image-export-worker.js');worker.onmessage=event=>{worker.terminate();event.data.error?reject(new Error(event.data.error)):resolve(event.data.blob);};worker.onerror=reject;worker.postMessage({source:sourceBlob,state});});
 const pixel=(canvas,x,y)=>[...canvas.getContext('2d').getImageData(x,y,1,1).data];
 async function check(name,state,verify){
  try{
   const preview=createCanvas(1,1);ImageRenderer.render(preview,photo,state,{createCanvas});verify?.(preview);
   const blob=await workerExport(state),bitmap=await createImageBitmap(blob),exported=createCanvas(bitmap.width,bitmap.height);exported.getContext('2d').drawImage(bitmap,0,0);bitmap.close();
   const before=preview.getContext('2d').getImageData(0,0,preview.width,preview.height).data,after=exported.getContext('2d').getImageData(0,0,exported.width,exported.height).data;
   let different=0,maxError=0;for(let i=0;i<before.length;i++){const error=Math.abs(before[i]-after[i]);if(error){different++;maxError=Math.max(maxError,error);}}
   // PNG's premultiplied-alpha round trip can round a handful of edge channels by one.
   if(exported.width!==preview.width||exported.height!==preview.height||maxError>1||different>before.length*.001)throw new Error('Preview/export mismatch: '+different+' channels, max '+maxError);
   tests.push({name,passed:true,width:exported.width,height:exported.height,pixelMatch:different===0,differentChannels:different,maxChannelError:maxError});
  }catch(error){tests.push({name,passed:false,error:String(error)});}
 }
 await check('crop source pixels',Object.assign(base(),{crop:{x:0,y:0,w:.5,h:1},output:{width:200,height:300}}),canvas=>{if(pixel(canvas,100,100).join(',')!=='224,32,32,255')throw new Error('Wrong crop');});
 let state=base();state.crop=ImageRenderer.cropForRatio(400,300,'1:1');state.output=ImageRenderer.outputForCrop(400,300,state.crop);await check('1:1 crop at native size',state);
 state=base();state.crop=ImageRenderer.cropForRatio(400,300,'9:16');state.output=ImageRenderer.outputForCrop(400,300,state.crop);await check('9:16 crop at native size',state);
 state=base();state.adjustments={exposure:.5,contrast:110,saturation:80};state.output={width:800,height:600};await check('light adjustments and exact export',state);
 photo.close();const result={passed:tests.every(test=>test.passed),count:tests.length,tests};report.textContent=JSON.stringify(result,null,2);report.dataset.done='true';
})().catch(error=>{const report=document.getElementById('report');report.textContent=JSON.stringify({passed:false,error:String(error)});report.dataset.done='true';});
