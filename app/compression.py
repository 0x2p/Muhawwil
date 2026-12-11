"""Bounded, offline compression. Originals are read only; sizes are measured in bytes."""
from io import BytesIO
from pathlib import Path
import math
import shutil
import tempfile
from PIL import Image
from . import registry
from .engines import ConversionError, image_open, number, save_image

IMAGE_INPUTS = ['jpg','png','webp','heic','avif','tiff','bmp','ico','gif']
VIDEO_INPUTS = ['mp4','mov','mkv','webm','avi','wmv']
AUDIO_INPUTS = ['mp3','m4a','wav','flac','ogg','opus','aiff','wma','aac']


def settings(opts):
    strength = number(opts, 'strength', 50, 1, 90)
    target = int(number(opts, 'targetBytes', 0, 0, 64*1024*1024))
    if target and target < 1024:
        raise ConversionError('الحجم المستهدف صغير جدًا. اختر 1 KB أو أكثر.')
    return strength, target


def image(file, opts, folder, strength, target):
    if file.get('frames', 1) > 1:
        raise ConversionError('الصورة متعددة الصفحات لا تدعم الضغط هنا. اختر صورة بصفحة واحدة.')
    im = image_open(file, {k: opts[k] for k in ('width','height') if k in opts}, folder)
    fmt = {'bmp':'png','ico':'png','gif':'png'}.get(file['format'],file['format'])
    output = folder/('compressed.'+fmt)

    def encode(quality):
        if fmt == 'png':
            # Palette compression retains alpha; unlike JPEG it never adds a background.
            colors = max(16, min(256, round(quality*2.56)))
            im.quantize(colors=colors, method=Image.Quantize.FASTOCTREE).save(output, optimize=True)
        elif fmt == 'tiff':
            im.quantize(colors=max(16,min(256,round(quality*2.56))),method=Image.Quantize.FASTOCTREE).convert('RGBA').save(output, compression='tiff_deflate')
        else:
            save_image(im,output,fmt,{'quality':quality})
        return output.stat().st_size

    if not target:
        encode(max(10, round(100-strength*.85)))
        return output
    # Find the highest sampled quality satisfying a strict byte limit. Dimensions stay fixed.
    best = folder/('best.'+fmt)
    low, high = 10, 95
    if encode(low) > target:
        raise ConversionError('ما قدرنا نوصل للحجم المطلوب للصورة. ارفع الحجم أو قلّل الأبعاد.')
    shutil.copyfile(output,best)
    for _ in range(7):
        if low > high: break
        quality = (low+high)//2
        if encode(quality) <= target:
            shutil.copyfile(output,best); low=quality+1
        else: high=quality-1
    return best


def pdf(file, folder, strength, target, progress):
    import pymupdf
    source = Path(file['path'])
    best = folder/'best.pdf'
    with pymupdf.open(source) as doc:
        if doc.get_sigflags() > 0:
            raise ConversionError('ملف PDF فيه توقيع رقمي. احفظ نسخة غير موقعة قبل ضغطها.')
        doc.save(best,garbage=3,deflate=True,use_objstms=1)
    if target and best.stat().st_size <= target: return best
    quality = max(20, round(100-strength*.8))
    dpi = round(250-strength*1.8)
    attempts = [(quality,dpi)] if not target else [(85,220),(70,180),(55,140),(40,110),(25,85),(15,60)]
    for attempt,(quality,dpi) in enumerate(attempts):
        candidate = folder/'candidate.pdf'
        with pymupdf.open(source) as doc:
            # A shared image must fit its largest placement anywhere in the document.
            placements = {}
            for page in doc:
                for item in page.get_image_info(xrefs=True):
                    xref = item['xref']
                    if not xref: continue
                    rect = pymupdf.Rect(item['bbox'])
                    w,h = max(1,math.ceil(rect.width*dpi/72)),max(1,math.ceil(rect.height*dpi/72))
                    old = placements.get(xref,(0,0,page.number))
                    placements[xref] = (max(w,old[0]),max(h,old[1]),page.number)
            for xref,(width,height,page_no) in placements.items():
                extracted = doc.extract_image(xref)
                if not extracted or extracted.get('smask'): continue
                with Image.open(BytesIO(extracted['image'])) as original:
                    if original.width*original.height > Image.MAX_IMAGE_PIXELS:
                        raise ConversionError('إحدى صور PDF أكبر من الحد الآمن للمعالجة.')
                    image = original.convert('RGB');image.thumbnail((width,height),Image.Resampling.LANCZOS)
                    stream = BytesIO();image.save(stream,format='JPEG',quality=quality,optimize=True)
                data = stream.getvalue()
                if len(data) < len(extracted['image']): doc[page_no].replace_image(xref,stream=data)
            doc.save(candidate,garbage=3,deflate=True,use_objstms=1)
        if candidate.stat().st_size < best.stat().st_size: shutil.copyfile(candidate,best)
        progress((attempt+1)/len(attempts)*85)
        if target and best.stat().st_size <= target: break
    if target and best.stat().st_size > target:
        raise ConversionError('ما قدرنا نوصل للحجم المطلوب لـ PDF مع الحفاظ على الصفحات. ارفع الحجم المستهدف.')
    return best


def media(file, folder, strength, target, progress):
    from .extended import command, probe
    data = probe(file['path']);streams = data.get('streams',[])
    duration = float(data.get('format',{}).get('duration') or file.get('duration') or 0)
    if not math.isfinite(duration) or duration <= 0: raise ConversionError('تعذّر معرفة مدة الملف لضبط الضغط.')
    video = any(s.get('codec_type')=='video' for s in streams)
    audio = any(s.get('codec_type')=='audio' for s in streams)
    if not video and not audio: raise ConversionError('الملف ما فيه مسار صوت أو فيديو صالح.')
    fmt = 'mp4' if video else file['format'] if file['format'] in {'mp3','m4a','ogg','opus','wma'} else 'mp3'
    output = folder/('compressed.'+fmt)
    base = [registry.FFMPEG,'-nostdin','-v','error','-protocol_whitelist','file,pipe','-i',file['path']]
    if not video:
        # Actual duration and container overhead determine the allowed audio bitrate.
        bitrate = min(192,max(32,round(224-strength*2)))
        if target: bitrate = min(320,math.floor(target*.94*8/duration/1000))
        if bitrate < 32: raise ConversionError('الحجم المطلوب صغير بالنسبة لمدة الصوت. ارفع الحجم المستهدف.')
        codec,mux = {'mp3':('libmp3lame','mp3'),'m4a':('aac','ipod'),'ogg':('libvorbis','ogg'),'opus':('libopus','opus'),'wma':('wmav2','asf')}[fmt]
        for attempt in range(3 if target else 1):
            args = base+['-map','0:a:0','-vn','-map_metadata','-1','-c:a',codec,'-b:a',str(bitrate)+'k','-ac','2','-ar','44100' if fmt!='opus' else '48000','-f',mux,'-threads','2','-y',output]
            command(args,600);progress(85)
            actual = output.stat().st_size
            if not target or actual <= target: return output
            bitrate = math.floor(bitrate*target/actual*.94)
            if bitrate < 32: break
    else:
        audio_rate = 64 if target else max(64,round(160-strength))
        audio_args = ['-map','0:a:0?','-c:a','aac','-b:a',str(audio_rate)+'k','-ac','2'] if audio else []
        encode = ['-map','0:v:0','-c:v','libx264','-preset','fast','-vf','scale=max(2\\,trunc(iw/2)*2):max(2\\,trunc(ih/2)*2)','-pix_fmt','yuv420p','-threads','2']
        if not target:
            command(base+encode+audio_args+['-crf',str(round(19+strength*.2)),'-map_metadata','-1','-movflags','+faststart','-y',output],600)
            return output
        bitrate = math.floor(target*.94*8/duration/1000)-(audio_rate if audio else 0)
        for attempt in range(2):
            if bitrate < 32: break
            rate = ['-b:v',str(bitrate)+'k','-passlogfile',folder/'video-pass']
            # Two-pass encoding uses real frame complexity instead of a guessed CRF size.
            command(base+encode+rate+['-pass','1','-an','-f','null','-y','NUL'],600)
            progress(40+attempt*20)
            command(base+encode+rate+['-pass','2']+audio_args+['-map_metadata','-1','-movflags','+faststart','-y',output],600)
            actual=output.stat().st_size
            if actual <= target: return output
            bitrate=math.floor((bitrate+(audio_rate if audio else 0))*target/actual*.93)-(audio_rate if audio else 0)
    raise ConversionError('ما قدرنا نوصل للحجم المطلوب لهالمدة. ارفع الحجم المستهدف وحاول مرة ثانية.')


def compress(file, opts, work, progress=lambda value:None):
    strength,target = settings(opts)
    source = Path(file['path']);before = source.stat().st_size
    folder = Path(tempfile.mkdtemp(prefix='compress-',dir=work))
    resize = file['format'] in IMAGE_INPUTS and any(opts.get(key) not in (None,'','0',0) for key in ('width','height'))
    if target and before <= target and not resize:
        return source,[f"{file['name']}: حجمه أقل من الحجم المستهدف؛ بقي كما هو."]
    if file['format']=='pdf': result=pdf(file,folder,strength,target,progress)
    elif file['format'] in VIDEO_INPUTS+AUDIO_INPUTS or file['format']=='gif' and file.get('frames',1)>1:
        result=media(file,folder,strength,target,progress)
    elif file['format'] in IMAGE_INPUTS: result=image(file,opts,folder,strength,target)
    else: raise ConversionError('الضغط متاح للصور والفيديو والصوت وملفات PDF فقط.')
    after=result.stat().st_size
    if target and after>target: raise ConversionError('تعذّر الوصول للحجم المستهدف. ارفعه وحاول مرة ثانية.')
    if after>=before and not resize:
        return source,[f"{file['name']}: ما صغر حجمه أكثر؛ احتفظنا بنسخة مطابقة للأصل."]
    saved=(1-after/before)*100
    change=f'توفير {saved:.1f}%' if saved>=0 else f'زيادة {abs(saved):.1f}% بسبب الأبعاد المطلوبة'
    note=f"{file['name']}: {before/1024:.1f} KB → {after/1024:.1f} KB · {change}."
    if result.suffix.lower()!=Path(file['name']).suffix.lower(): note+=f' الصيغة الناتجة {result.suffix[1:].upper()}.'
    return result,[note]
