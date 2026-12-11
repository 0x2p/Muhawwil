"""Read-only preflight estimates. No job, export or history record is created."""
from io import BytesIO
import math
from pathlib import Path
import tempfile
from PIL import Image
from .compression import IMAGE_INPUTS, VIDEO_INPUTS, AUDIO_INPUTS, settings
from .engines import image_open, save_image, ConversionError


def bounds(before, predicted, uncertainty=.25, resize=False):
    ceiling = before if not resize else 256*1024*1024
    low = min(ceiling,max(1,math.floor(predicted*(1-uncertainty))))
    high = min(ceiling,max(low,math.ceil(predicted*(1+uncertainty))))
    return dict(before=before,low=low,high=high)


def one(file, opts, work):
    before=Path(file['path']).stat().st_size
    strength,target=settings(opts);fmt=file['format']
    resize=fmt in IMAGE_INPUTS and any(opts.get(key) not in (None,'','0',0) for key in ('width','height'))
    if target:
        # A target is an intention, never a claim that a particular file can achieve it.
        return dict(before=before,low=min(before,target) if not resize else target,high=min(before,target) if not resize else target,mode='target')
    if fmt in IMAGE_INPUTS and not (fmt=='gif' and file.get('frames',1)>1):
        if file.get('frames',1)>1:raise ConversionError('الصورة متعددة الصفحات لا تدعم تقدير الضغط.')
        image=image_open(file,{key:opts[key] for key in ('width','height') if key in opts},work)
        area=image.width*image.height;image.thumbnail((1024,1024),Image.Resampling.LANCZOS)
        scale=area/(image.width*image.height);quality=max(10,round(100-strength*.85))
        output=work/'sample';output_fmt={'bmp':'png','ico':'png','gif':'png'}.get(fmt,fmt)
        if output_fmt in {'png','tiff'}:
            encoded=image.quantize(colors=max(16,min(256,round(quality*2.56))),method=Image.Quantize.FASTOCTREE)
            if output_fmt=='tiff':encoded.convert('RGBA').save(output,format='TIFF',compression='tiff_deflate')
            else:encoded.save(output,format='PNG',optimize=True)
        else:save_image(image,output,output_fmt,{'quality':quality})
        predicted=output.stat().st_size*scale
        # Sampling can smooth detail, especially in photos and noisy PNGs.
        result=bounds(before,predicted,.45 if scale>1 else .08,resize)
        if scale>1 and not resize:result['high']=before
        return result
    if fmt=='pdf':
        import pymupdf
        with pymupdf.open(file['path']) as doc:
            if doc.get_sigflags()>0:raise ConversionError('تقدير الضغط غير متاح للملفات الموقعة.')
            seen=set();image_bytes=0
            for page in doc:
                for image in page.get_images():
                    xref,mask=image[:2]
                    if xref in seen or mask:continue
                    seen.add(xref);image_bytes+=len(doc.xref_stream_raw(xref) or b'')
            image_bytes=min(before,image_bytes)
            if not image_bytes:
                structural=len(doc.tobytes(garbage=3,deflate=True,use_objstms=1))
                return bounds(before,structural,.06)
            retained=.85-strength*.006
            result=bounds(before,(before-image_bytes)+image_bytes*retained,.3)
            result['high']=before  # Embedded images may already be efficiently compressed.
            return result
    if fmt in VIDEO_INPUTS+AUDIO_INPUTS+['gif']:
        from .extended import probe
        data=probe(file['path']);duration=float(data.get('format',{}).get('duration') or 0)
        if not math.isfinite(duration) or duration<=0:raise ConversionError('مدة الملف غير متاحة.')
        video=any(stream.get('codec_type')=='video' for stream in data.get('streams',[]))
        if not video:
            bitrate=min(192,max(32,round(224-strength*2)))
            return bounds(before,duration*bitrate*1000/8+4096,.12)
        # CRF output depends on frame complexity and the original codec; show a wide range.
        result=bounds(before,before*(.85-strength*.007),.4)
        result['high']=before  # Already compressed footage can have zero further savings.
        return result
    raise ConversionError('نوع الملف لا يدعم الضغط.')


def estimate(files, opts):
    settings(opts)
    items=[]
    with tempfile.TemporaryDirectory(prefix='muhawwil-estimate-') as folder:
        for file in files:
            try:items.append(one(file,opts,Path(folder))|{'id':file.get('id'),'available':True})
            except (ConversionError,ValueError,OSError):items.append(dict(id=file.get('id'),available=False,before=Path(file['path']).stat().st_size))
    available=all(item['available'] for item in items)
    result=dict(available=available,before=sum(item['before'] for item in items),items=items,mode='target' if opts.get('targetBytes') else 'estimate')
    if available:result.update(low=sum(item['low'] for item in items),high=sum(item['high'] for item in items))
    return result
