"""Shared, bounded sine easing for the native wheel and GSAP fallback."""
def ease(value):return math.sin(max(0,min(1,value))*math.pi/2)
def mix(a,b,value):
 t=max(0,min(1,value));a=a.lstrip('#');b=b.lstrip('#')
 return '#'+''.join(f'{round(int(a[i:i+2],16)+(int(b[i:i+2],16)-int(a[i:i+2],16))*t):02x}' for i in (0,2,4))


# Shared with the GSAP helper so its opening and the Python fallback stay identical.
import json,math
from pathlib import Path
MOTION=json.loads(Path(__file__).with_name('wheel_motion.json').read_text(encoding='utf-8'))
OPEN_SCALE=MOTION['openScale'];OPEN_ROTATION=MOTION['openRotation'];OPEN_DURATION=MOTION['openDuration'];FRAME_MS=MOTION['frameMs'];HOVER_DURATION=MOTION['hoverDuration']
def opening_pose(progress):
 value=math.sin(max(0,min(1,progress))*math.pi/2)
 return OPEN_SCALE+(1-OPEN_SCALE)*value,OPEN_ROTATION*(1-value)
def frame_delay(started,now):
 # Rendering consumes part of the frame budget, rather than adding a full wait after it.
 return max(1,round(FRAME_MS-(now-started)*1000))
