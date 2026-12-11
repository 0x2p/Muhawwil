"""A fresh process per task keeps PDFium calls isolated and cancellation effective."""
import json, mimetypes, sys, time, traceback, zipfile
from pathlib import Path
from .engines import inspect_file, convert, ConversionError

def atomic(path,value):
    temp=path.with_suffix('.tmp'); temp.write_text(json.dumps(value,ensure_ascii=False),encoding='utf-8')
    # Windows can briefly deny replacement while the UI reads the previous status.
    # Keep that valid snapshot and retry only the rename, never a partial JSON write.
    for attempt in range(12):
        try:temp.replace(path);return
        except PermissionError:
            if attempt==11:raise
            time.sleep(min(.005*(attempt+1),.05))

def main():
    mode=sys.argv[1]; manifest=Path(sys.argv[2]); data=json.loads(manifest.read_text(encoding='utf-8')); status=manifest.parent/'status.json'
    try:
        if mode=='video-preview':
            from .video_editor import prepare
            atomic(manifest.parent/'video-info.json',prepare(data,manifest.parent));return
        if mode=='image-preview':
            from .engines import image_open
            image=image_open(data,{},manifest.parent)
            temp=manifest.parent/'editor-preview.tmp';image.save(temp,format='PNG');temp.replace(manifest.parent/'editor.png')
            atomic(manifest.parent/'editor.json',dict(width=image.width,height=image.height));return
        if mode=='estimate':
            from .compression_estimate import estimate
            atomic(manifest.parent/'estimate.json',estimate(data['files'],data.get('options',{})));return
        if mode=='inspect':
            meta=inspect_file(data['path'],data['name']); atomic(manifest.parent/'meta.json',meta); return
        def progress(value): atomic(status,dict(state='running',progress=round(value),message='جارٍ حفظ الفيديو' if data['tool']=='video_edit' else 'جارٍ ضغط الملفات' if data['tool']=='compress' else 'جارٍ تحويل الملفات'))
        progress(2)
        results,notes=convert(data['files'],data['tool'],data['format'],data.get('options',{}),manifest.parent/'output',progress)
        prefix=data.get('options',{}).get('namePrefix','').strip()
        if prefix:
            from .engines import safe_name
            renamed=[]
            for i,p in enumerate(results):
                target=p.with_name(safe_name(prefix)+f'-{i+1}'+p.suffix)
                while target!=p and target.exists(): target=p.with_name(safe_name(prefix)+f'-result-{i+1}-'+__import__('secrets').token_hex(4)+p.suffix)
                p.rename(target); renamed.append(target)
            results=renamed
        info=[]
        for p in results:
            if p.stat().st_size>256*1024*1024: raise ConversionError('حجم النتيجة يتجاوز حد التنزيل لهذه النسخة.')
            info.append(dict(name=p.name,size=p.stat().st_size,type=mimetypes.guess_type(p.name)[0] or 'application/octet-stream'))
        if len(results)>1:
            with zipfile.ZipFile(manifest.parent/'all-results.zip','w',zipfile.ZIP_DEFLATED) as z:
                for p in results: z.write(p,p.name)
        # Safe preview generated from the output, never an executable document preview.
        from PIL import Image
        first=results[0]
        try:
            if first.suffix.lower()=='.pdf':
                import pypdfium2 as pdfium
                doc=pdfium.PdfDocument(first); page=doc[0]; w,h=page.get_size(); bitmap=page.render(scale=min(700/w,700/h)); im=bitmap.to_pil().copy(); bitmap.close(); page.close(); doc.close()
            else: im=Image.open(first).convert('RGBA')
            im.thumbnail((700,700)); im.save(manifest.parent/'preview.png')
        except Exception: pass
        atomic(status,dict(state='completed',progress=100,results=info,notes=notes,preview=(manifest.parent/'preview.png').exists()))
    except Exception as exc:
        known=isinstance(exc,ConversionError)
        message=str(exc) if known else 'تعذّر معالجة الملف. تأكد من سلامته وصيغته، أو جرّب ملفًا أصغر.'
        atomic(status,dict(state='failed',progress=0,message=message))
        # Detailed errors remain local and omit file contents.
        (manifest.parent/'error.txt').write_text(type(exc).__name__+': '+str(exc)[:1500],encoding='utf-8')
        sys.exit(1)

if __name__=='__main__': main()

