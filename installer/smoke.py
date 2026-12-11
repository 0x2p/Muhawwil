"""Run against the staged or installed release with its bundled interpreter."""
from pathlib import Path
import json
import os
import subprocess
import sys
import time

app, work = [Path(value).resolve() for value in sys.argv[1:]]
work.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(app))

from app import settings, server, history, operations
from app.registry import BUNDLE, FFMPEG, NODE, SHARP, HAS_HEIF, capabilities
from app.engines import inspect_file, convert
from app.wheel_jobs import convert_drop
from app.gsap_motion import GsapMotion
from PIL import Image
from reportlab.pdfgen import canvas

assert BUNDLE == app/'runtime'
assert all(Path(value).resolve().is_relative_to(app) for value in (NODE, SHARP, FFMPEG))
assert HAS_HEIF and any(x['id']=='pdf_document' and 'docx' in x['outputs'] for x in capabilities())

import tkinter
import webview.platforms.winforms
import webview.platforms.edgechromium
window = tkinter.Tk()
window.withdraw()
window.update()
window.destroy()
print('PASS: bundled Python, WebView2 bindings and Tk', flush=True)

settings.CONFIG = work/'preferences.json'
history.DATABASE = operations.DATABASE = work/'history.sqlite3'
server.RUNTIME = work/'runtime'
server.FILES, server.JOBS = server.RUNTIME/'files', server.RUNTIME/'jobs'
for folder in (server.FILES,server.JOBS):
    folder.mkdir(parents=True,exist_ok=True)
settings.save(str(work/'outputs'))
settings.set_language('en')
settings.set_theme('dark')
image = work/'Arabic-name.png'
Image.new('RGB',(80,60),'#8c71da').save(image)
job = convert_drop([str(image)],{'tool':'image','format':'jpg'})
assert Path(job['savedPaths'][0]) == work/'Arabic-name.jpg'
print('PASS: wheel PNG to JPG, adjacent save and persistent history', flush=True)

def check(source, tool, target, name):
    meta=inspect_file(source,source.name)|{'path':str(source)}
    results,_=convert([meta],tool,target,{},work/name/'output')
    assert results and all(p.stat().st_size for p in results)

svg = work/'shape.svg'
svg.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="40" height="30"><rect width="40" height="30" fill="purple"/></svg>',encoding='utf-8')
check(svg,'image','png','svg')
heic = work/'sample.heic'
Image.new('RGB',(32,24),'purple').save(heic)
check(heic,'image','jpg','heic')
pdf = work/'sample.pdf'
doc=canvas.Canvas(str(pdf))
doc.drawString(72,720,'Muhawwil installer verification')
doc.save()
check(pdf,'pdf_images','png','pdf-image')
check(pdf,'pdf_document','docx','pdf-docx')
print('PASS: SVG, HEIC, PDF to PNG and PDF to DOCX', flush=True)

motion=GsapMotion()
try:
    motion.send(4,2,reset=True,reduced=True)
    deadline=time.monotonic()+5
    while time.monotonic()<deadline:
        frame=motion.latest_frame()
        if frame and frame['weights'][2]==1:break
        time.sleep(.02)
    else:raise AssertionError('Wheel animation frame unavailable')
finally:motion.close()

video = work/'sample.mp4'
subprocess.run([FFMPEG,'-v','error','-f','lavfi','-i','color=c=purple:s=160x120:r=10:d=1',
                '-c:v','libx264','-pix_fmt','yuv420p','-y',str(video)],check=True,timeout=30)
check(video,'media_video','webm','video')
table=work/'table.csv'
table.write_text('name,value\none,1\ntwo,2\n',encoding='utf-8')
check(table,'table','xlsx','table')
print('PASS: Node wheel motion, MP4 to WebM and CSV to XLSX', flush=True)
print(json.dumps({'passed':True, 'capabilities':len(capabilities())}),flush=True)
