/* A destination chooses its compatible engine; advanced tools remain explicit. */
(function(root){
 'use strict';
 const operations=new Set(['pdf_merge','pdf_pages','pdf_split','pdf_compress','pdf_extract']);
 function sourceLabel(formats){const unique=[...new Set(formats)];return unique.length===1?unique[0].toUpperCase():unique.length?'FILES':'FILE';}
 function routes(tools,formats){
  if(!formats.length)return [];
  const seen=new Set(),result=[];
  for(const tool of tools){
   if(['compress','image_edit','video_edit'].includes(tool.id)||operations.has(tool.id)||!formats.every(f=>tool.inputs.includes('*')||tool.inputs.includes(f)))continue;
   for(const format of tool.outputs){
    if(seen.has(format)||formats.every(f=>f===format)||format==='gz'&&formats.length>1||tool.id==='media_video'&&format==='mp3'&&formats.every(f=>f==='gif'))continue;
    seen.add(format);result.push({format,tool:tool.id});
   }
  }
  return result;
 }
 const flow={routes,sourceLabel};
 if(typeof module!=='undefined'&&module.exports)module.exports=flow;
 else root.ConversionFlow=flow;
})(typeof window==='undefined'?globalThis:window);
