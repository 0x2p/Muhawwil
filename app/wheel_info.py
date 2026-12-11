"""Small selection captions; filesystem work stays outside the animation loop."""
from pathlib import Path
import os
from .wheel_model import extension

def format_size(value):
 if value is None:return '—'
 value=max(0,value)
 for unit in ('B','KB','MB','GB','TB'):
  if value<1024 or unit=='TB':
   number=str(int(value)) if unit=='B' else f'{value:.1f}'.rstrip('0').rstrip('.')
   return f'{number} {unit}'
  value/=1024

def selection_info(paths):
 """Read file sizes once per selection, never once per rendered frame."""
 paths=[Path(path) for path in paths]
 if not paths:return ('FILE','—')
 types=set();total=0;known=True;has_folder=False
 for path in paths:
  try:
   if path.is_dir():types.add('FOLDER');has_folder=True
   else:types.add(extension(path).upper() or 'FILE');total+=path.stat().st_size
  except OSError:types.add(extension(path).upper() or 'FILE');known=False
 label=next(iter(types)) if len(types)==1 else 'FILES'
 if len(paths)>1:label+=f' ×{len(paths)}'
 return (label,'…' if has_folder else format_size(total if known else None))

def folder_selection_info(paths,cancelled=lambda:False):
 """Logical size of regular files; skip links/junctions and stop when dismissed."""
 label,_=selection_info(paths);pending=[Path(path) for path in paths];total=0;complete=True
 while pending:
  if cancelled():return None
  path=pending.pop()
  try:
   if path.is_symlink() or (hasattr(path,'is_junction') and path.is_junction()):continue
   if path.is_dir():
    with os.scandir(path) as entries:
     for entry in entries:
      if cancelled():return None
      pending.append(Path(entry.path))
   elif path.is_file():total+=path.stat().st_size
   else:complete=False
  except OSError:complete=False
 size=format_size(total)
 return (label,size if complete else '≥ '+size if total else '—')
