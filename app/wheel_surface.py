"""Small native menu surfaces, antialiased at 2x; shared by preview and live wheel."""
from PIL import Image,ImageDraw,ImageFont
from functools import lru_cache
import math
from pathlib import Path
from .wheel_animation import mix
SIZE=264;RATIO=2;CENTER=SIZE/2
TRANSPARENT_KEY='#010203'
PALETTES={
 'light':{'body':'#EDEDF1','rim':'#D1D1D8','face':'#FAFAFC','edge':'#FFFFFF','ink':'#313138','muted':'#6B6B74','center':'#F5F5F8','accent':'#5B3EE4','selection':'#E2DAFA','selectedInk':'#4B3291'},
 'dark':{'body':'#171b20','rim':'#171b20','face':'#262c33','edge':'#555d66','ink':'#FAFAFC','muted':'#CBD2DB','center':'#23292f','accent':'#B5A4FF','selection':'#414951','selectedInk':'#FFFFFF'}}
def polar(r,a):return (CENTER+r*math.cos(math.radians(a)),CENTER+r*math.sin(math.radians(a)))
def rounded_sector(index,count):
 start=index*360/count-90-180/count+1;end=start+360/count-2;outer=115;inner=46;corner=5
 points=[]
 def line(p):points.append(p)
 def curve(a,c,b):
  for i in range(1,9):
   t=i/8;line(((1-t)**2*a[0]+2*(1-t)*t*c[0]+t*t*b[0],(1-t)**2*a[1]+2*(1-t)*t*c[1]+t*t*b[1]))
 def arc(r,a,b):
  for i in range(1,23):line(polar(r,a+(b-a)*i/22))
 line(polar(outer-corner,start));curve(points[-1],polar(outer,start),polar(outer,start+3));arc(outer,start+3,end-3);curve(points[-1],polar(outer,end),polar(outer-corner,end));line(polar(inner+corner,end));curve(points[-1],polar(inner,end),polar(inner,end-7));arc(inner,end-7,start+7);curve(points[-1],polar(inner,start),polar(inner+corner,start));return points
@lru_cache(maxsize=32)
def mask_for(index,count):
 mask=Image.new('L',(SIZE*RATIO,SIZE*RATIO));draw=ImageDraw.Draw(mask);draw.polygon([(round(x*RATIO),round(y*RATIO)) for x,y in rounded_sector(index,count)],fill=255);return mask

def hit_test(x,y,count):
 """Use the painted shape: gaps, the centre and the outer rim never convert."""
 if not count or not (0<=x<SIZE and 0<=y<SIZE):return None
 angle=(math.degrees(math.atan2(y-CENTER,x-CENTER))+90+180/count)%360
 index=int(angle/(360/count))
 return index if mask_for(index,count).getpixel((int(x*RATIO),int(y*RATIO)))>128 else None
@lru_cache(maxsize=8)
def font(size,bold=False):
 path=Path('C:/Windows/Fonts')/('seguisb.ttf' if bold else 'segoeui.ttf')
 return ImageFont.truetype(str(path),round(size*RATIO)) if path.exists() else ImageFont.load_default()
def text(draw,xy,value,color,size,bold=False):draw.text((xy[0]*RATIO,xy[1]*RATIO),value,fill=color,font=font(size,bold),anchor='mm')
@lru_cache(maxsize=12)
def base_surface(labels,theme):
 palette=PALETTES[theme];im=Image.new('RGBA',(SIZE*RATIO,SIZE*RATIO));draw=ImageDraw.Draw(im)
 def oval(box,fill,outline=None):draw.ellipse(tuple(round(v*RATIO) for v in box),fill=fill,outline=outline,width=RATIO)
 count=len(labels)
 if count:
  oval((8,9,256,257),palette['rim']);oval((9,9,255,255),palette['body'])
 else:
  # A folder currently has information only, so avoid an empty ring of actions.
  oval((89,89,175,175),palette['rim'])
 for i,label in enumerate(labels):
  im.paste(palette['face'],(0,0,im.width,im.height),mask_for(i,count))
  if theme=='dark':
   points=[(round(x*RATIO),round(y*RATIO)) for x,y in rounded_sector(i,count)]
   ImageDraw.Draw(im).line(points+[points[0]],fill=palette['edge'],width=1,joint='curve')
 draw=ImageDraw.Draw(im)
 for i,label in enumerate(labels):
  angle=math.radians(i*360/count-90);xy=(CENTER+83*math.cos(angle),CENTER+83*math.sin(angle));text(draw,xy,label,palette['ink'],11.5,True)
 return im

@lru_cache(maxsize=48)
def center_surface(info,theme):
 palette=PALETTES[theme];im=Image.new('RGBA',(82*RATIO,82*RATIO));draw=ImageDraw.Draw(im)
 draw.ellipse((0,0,82*RATIO-1,82*RATIO-1),fill=palette['center'],outline=palette['edge'] if theme=='dark' else None)
 # Keep the approved logo visible while hovering a destination.
 for shape in [[(40,96),(104,32),(216,32),(216,80),(124,80),(88,116),(88,144),(40,144)],[(40,176),(132,176),(168,140),(168,112),(216,112),(216,160),(152,224),(40,224)]]:
  draw.polygon([((41-14+x*28/256)*RATIO,(10+y*28/256)*RATIO) for x,y in shape],fill=palette['accent'])
 kind,size=info
 # Fit batch/type captions inside the unchanged 82px centre.
 caption_size=10
 while caption_size>7 and draw.textlength(kind,font=font(caption_size,True))>62*RATIO:caption_size-=.5
 text(draw,(41,47),kind,palette['ink'],caption_size,True)
 text(draw,(41,61),size,palette['muted'],10)
 return im

def render(labels,weights,theme='light',selected=None,info=None):
 labels=tuple(labels);palette=PALETTES[theme];im=base_surface(labels,theme).copy();count=len(labels)
 for i,weight in enumerate(weights[:count]):
  if weight<=0:continue
  mask=mask_for(i,count);box=mask.getbbox()
  im.paste(mix(palette['face'],palette['selection'],weight),box,mask.crop(box))
  angle=math.radians(i*360/count-90);xy=(CENTER+83*math.cos(angle),CENTER+83*math.sin(angle));text(ImageDraw.Draw(im),xy,labels[i],mix(palette['ink'],palette['selectedInk'],weight),11.5,True)
 im.alpha_composite(center_surface(tuple(info or ('FILE','—')),theme),(91*RATIO,91*RATIO))
 return im.resize((SIZE,SIZE),Image.Resampling.LANCZOS)

def native_surface(image):
 """Exact RGB colour key avoids Tk blending low-alpha edges with its black canvas."""
 mask=image.getchannel('A').point(lambda alpha:255 if alpha>=128 else 0)
 surface=Image.new('RGB',image.size,TRANSPARENT_KEY)
 surface.paste(image.convert('RGB'),(0,0),mask)
 return surface


def opening_point(x,y,scale=1,rotation=0):
 """Map pointer coordinates through the same inverse transform as the opening image."""
 angle=math.radians(rotation);a=math.cos(angle)/scale;b=math.sin(angle)/scale
 return (CENTER+a*(x-CENTER)+b*(y-CENTER),CENTER-b*(x-CENTER)+a*(y-CENTER))

def opening_surface(image,scale=1,rotation=0):
 if abs(scale-1)<.00001 and abs(rotation)<.00001:return image
 angle=math.radians(rotation);a=math.cos(angle)/scale;b=math.sin(angle)/scale
 return image.transform(image.size,Image.Transform.AFFINE,(a,b,CENTER-a*CENTER-b*CENTER,-b,a,CENTER+b*CENTER-a*CENTER),Image.Resampling.BICUBIC)
