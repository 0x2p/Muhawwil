"""Format choices and geometry shared by the native desktop wheel and tests."""
from pathlib import Path
import math
from .registry import capabilities
ALIASES={'jpeg':'jpg','tif':'tiff','htm':'html','yml':'yaml','heif':'heic','markdown':'md','aif':'aiff'}
def extension(path):
 name=str(path).lower()
 return 'tar.gz' if name.endswith('.tar.gz') else ALIASES.get(Path(name).suffix[1:],Path(name).suffix[1:])
def choices(paths):
 if any(Path(p).is_dir() for p in paths):return [{'tool':'archive_pack','format':'zip','label':'ZIP'}]
 types={extension(p) for p in paths};result=[];seen=set()
 allowed={'image','icon','images_pdf','pdf_images','pdf_text','table','data','document_text','text_document','subtitles','office','media','archive_unpack','document_convert','spreadsheet','slides','pdf_document','media_audio','media_video'}
 for tool in capabilities():
  if tool['id'] not in allowed or not types or not types.issubset(set(tool['inputs'])):continue
  for fmt in tool['outputs']:
   if types=={fmt} or fmt in seen or fmt=='gz' and len(paths)>1 or types=={'gif'} and fmt=='mp3':continue
   seen.add(fmt);result.append({'tool':tool['id'],'format':fmt,'label':fmt.upper()})
 return result

def hit(x,y,count,inner=62,outer=182):
 radius=math.hypot(x,y)
 if not count or not inner<=radius<=outer:return None
 angle=(math.degrees(math.atan2(y,x))+90+180/count)%360
 return int(angle/(360/count))

def wedge(index,count,inner=67,outer=176):
 step=360/count;start=index*step-step/2-90+2;end=start+step-4
 points=[]
 for radius,angles in [(outer,[start+(end-start)*i/18 for i in range(19)]),(inner,[end-(end-start)*i/18 for i in range(19)])]:
  for angle in angles:points.extend((radius*math.cos(math.radians(angle)),radius*math.sin(math.radians(angle))))
 return points
