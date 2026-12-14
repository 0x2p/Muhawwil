from pathlib import Path
import json, os, shutil, threading
from .keybind import normalize
LOCK=threading.RLock()
THEMES = ('light', 'dark')
LANGUAGES = ('ar', 'en')

def appearance(theme):
    return theme if theme in THEMES else 'light'

CONFIG=Path(__file__).resolve().parents[1]/'preferences.json'

def load():
    with LOCK:
        defaults={'outputDirectory':str(Path.home()/'Documents'/'Muhawwil'),'wheelShortcut':'Shift','theme':None,'language':'ar'}
        try:
            stored=json.loads(CONFIG.read_text(encoding='utf-8'))
            if not isinstance(stored,dict):return defaults
            result=defaults|stored
            if result['language'] not in LANGUAGES:result['language']='ar'
            if result.get('theme') == 'glass':
                result['theme'] = 'dark'
            elif result.get('theme') not in THEMES:
                result['theme'] = None
            try:result['wheelShortcut']=normalize(result['wheelShortcut'])
            except ValueError:result['wheelShortcut']='Shift'
            return result
        except (OSError,ValueError):return defaults

def persist(values):
    CONFIG.parent.mkdir(parents=True,exist_ok=True)
    temp=CONFIG.with_suffix('.tmp');temp.write_text(json.dumps(values,ensure_ascii=False),encoding='utf-8');temp.replace(CONFIG)

def set_theme(theme):
    if theme not in THEMES:
        raise ValueError('اختر مظهرًا صالحًا.')
    with LOCK:
        values=load();values['theme']=theme;persist(values)
        return values

def set_language(language):
    if language not in LANGUAGES:
        raise ValueError('تعذّر تغيير لغة البرنامج. حاول مرة ثانية.')
    with LOCK:
        values = load()
        values['language'] = language
        persist(values)
        return values


def save(directory,wheel_shortcut=None,motion=None):
    shortcut=normalize(wheel_shortcut) if wheel_shortcut is not None else None
    p=Path(directory).expanduser()
    if not p.is_absolute():raise ValueError('اختر مسارًا كاملاً لمجلد الحفظ.')
    p.mkdir(parents=True,exist_ok=True)
    import tempfile
    with tempfile.TemporaryFile(dir=p):pass
    with LOCK:
        values=load();values['outputDirectory']=str(p)
        if shortcut is not None:values['wheelShortcut']=shortcut
        if isinstance(motion,bool):values['motionEnabled']=motion
        persist(values)
    return load()

def export_results(job):
    folder=Path(job['saveDirectory']);folder.mkdir(parents=True,exist_ok=True)
    saved=[]
    for result in job['results']:
        source=job['dir']/'output'/result['name'];candidate=folder/source.name;index=1
        while True:
            try:
                with candidate.open('xb') as target:
                    try:
                        with source.open('rb') as src: shutil.copyfileobj(src,target)
                    except Exception:
                        target.close();candidate.unlink(missing_ok=True);raise
                break
            except FileExistsError:
                candidate=folder/f'{source.stem} ({index}){source.suffix}';index+=1
        saved.append(str(candidate))
    return saved
