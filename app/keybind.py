"""User shortcuts and Windows polling, without recording keystrokes."""
MODIFIERS={'Ctrl':0x11,'Alt':0x12,'Shift':0x10}
PRIMARY={**{chr(n):n for n in range(65,91)},**{str(n):48+n for n in range(10)},**{f'F{n}':0x6F+n for n in range(1,13)},'Space':0x20}
NAMES={name.lower():name for name in (*MODIFIERS,*PRIMARY)}|{'control':'Ctrl','spacebar':'Space'}

def normalize(value):
 if not isinstance(value,str):raise ValueError('اختر زرًا أو اختصارًا صالحًا للعجلة.')
 parts=[]
 for token in value.split('+'):
  name=NAMES.get(token.strip().lower())
  if name is None or name in parts:raise ValueError('استخدم Ctrl أو Alt أو Shift مع حرف أو رقم أو F1–F12 أو Space.')
  parts.append(name)
 keys=[name for name in parts if name in PRIMARY]
 if len(keys)>1:raise ValueError('اختر زرًا أساسيًا واحدًا، ويمكنك إضافة Ctrl أو Alt أو Shift.')
 return '+'.join([name for name in MODIFIERS if name in parts]+keys)

def is_pressed(binding,down):
 parts=normalize(binding).split('+')
 if any(bool(down(code))!=(name in parts) for name,code in MODIFIERS.items()):return False
 if down(0x5B) or down(0x5C):return False
 return all(down(PRIMARY[name]) for name in parts if name in PRIMARY)
