"""Named Windows Startup shortcut; logon starts only the existing resident tray."""
from pathlib import Path
import os,sys,subprocess,threading,json,tempfile
try:import winreg
except ImportError:winreg=None

ROOT=Path(__file__).resolve().parents[1]
NAME='Muhawwil'
RUN=r'Software\Microsoft\Windows\CurrentVersion\Run'
APPROVED=r'Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run'
FOLDER_APPROVED=r'Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\StartupFolder'
LOCK=threading.RLock()

def read_value(path,name=NAME):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,path,0,winreg.KEY_READ) as key:return winreg.QueryValueEx(key,name)
    except FileNotFoundError:return None

def disabled(path,name=NAME):
    value=read_value(path,name)
    return bool(value and value[1]==winreg.REG_BINARY and len(value[0])>=4 and int.from_bytes(value[0][:4],'little') in (3,7))

def shortcut_path():
    import ctypes as C
    from ctypes import wintypes as W
    get_folder=C.WinDLL('shell32').SHGetFolderPathW
    get_folder.argtypes=[W.HWND,C.c_int,W.HANDLE,W.DWORD,W.LPWSTR];get_folder.restype=C.c_long
    buffer=C.create_unicode_buffer(260)
    if get_folder(None,7,None,0,buffer)!=0 or not buffer.value:raise OSError('تعذّر الوصول إلى مجلد بدء التشغيل في Windows.')
    return Path(buffer.value)/(NAME+'.lnk')

def legacy_registered():
    entry=read_value(RUN)
    return bool(entry and entry[1]==winreg.REG_SZ and entry[0])

def state():
    if os.name!='nt' or winreg is None:return dict(startupSupported=False,startupEnabled=False,startupRegistered=False,startupDisabledByWindows=False)
    with LOCK:
        link=shortcut_path();linked=link.is_file();legacy=legacy_registered()
        registered=linked or legacy
        blocked=disabled(FOLDER_APPROVED,link.name) if linked else disabled(APPROVED)
        return dict(startupSupported=True,startupEnabled=registered and not blocked,startupRegistered=registered,startupDisabledByWindows=registered and blocked)

def launch_parts():
    executable=Path(sys.executable).resolve()
    if executable.name.lower()=='python.exe':executable=executable.with_name('pythonw.exe')
    script=ROOT/'desktop.py'
    if not executable.is_file() or not script.is_file():raise ValueError('تعذّر العثور على ملف تشغيل البرنامج.')
    return executable,script

def launcher_target():
    launcher=ROOT/'Muhawwil.exe'
    if not launcher.is_file():raise OSError('تعذّر العثور على Muhawwil.exe. تأكد من اكتمال ملفات البرنامج.')
    return launcher

def launcher_stamp():return str(launcher_target())+'|startup-brand-v1'

def command():return subprocess.list2cmdline([str(launcher_target()),'--background'])

def remember_runtime(executable):
    runtime=ROOT/'.runtime';runtime.mkdir(exist_ok=True)
    temporary=runtime/'python-path.tmp';temporary.write_text(str(executable),encoding='utf-8');temporary.replace(runtime/'python-path.txt')

# Fixed script + JSON stdin: user paths never become PowerShell source.
LINK_SCRIPT=r"""$ErrorActionPreference='Stop'
$entry=[Console]::In.ReadToEnd() | ConvertFrom-Json
$shell=New-Object -ComObject WScript.Shell
$link=$shell.CreateShortcut($entry.path)
$link.TargetPath=$entry.target
$link.Arguments=$entry.arguments
$link.WorkingDirectory=$entry.directory
$link.IconLocation=$entry.icon
$link.Description='مُحوّل'
$link.WindowStyle=7
$link.Save()
"""

def write_shortcut(destination):
    executable,script=launch_parts();launcher=launcher_target()
    remember_runtime(executable)
    powershell=Path(os.environ.get('SystemRoot','C:/Windows'))/'System32/WindowsPowerShell/v1.0/powershell.exe'
    if not powershell.is_file():raise OSError('تعذّر الوصول إلى أداة اختصارات Windows.')
    destination.parent.mkdir(parents=True,exist_ok=True)
    # Keep a failed/partial file out of the actual Startup list.
    with tempfile.TemporaryDirectory(prefix='.muhawwil-',dir=destination.parent) as folder:
        temporary=Path(folder)/destination.name
        data=dict(path=str(temporary),target=str(launcher),arguments='--background',directory=str(ROOT),icon=str(ROOT/'public/Muhawwil.ico')+',0')
        result=subprocess.run([str(powershell),'-NoProfile','-NonInteractive','-STA','-Command',LINK_SCRIPT],input=json.dumps(data),text=True,encoding='utf-8',errors='replace',stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,timeout=15,creationflags=subprocess.CREATE_NO_WINDOW)
        if result.returncode or not temporary.is_file():raise OSError('تعذّر تسجيل البرنامج في بدء التشغيل. حاول مرة ثانية.')
        temporary.replace(destination)

def remove_value(path,name=NAME):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,path,0,winreg.KEY_SET_VALUE) as key:winreg.DeleteValue(key,name)
    except FileNotFoundError:pass

def remove_legacy():
    remove_value(RUN);remove_value(APPROVED)

def set_enabled(enabled):
    if type(enabled) is not bool:raise ValueError('اختر تفعيل بدء التشغيل أو إيقافه.')
    if os.name!='nt' or winreg is None:raise OSError('بدء التشغيل متاح على Windows فقط.')
    with LOCK:
        link=shortcut_path()
        if enabled:
            write_shortcut(link)
            (ROOT/'.runtime/startup-launcher.txt').write_text(launcher_stamp(),encoding='utf-8')
            # Explicit opt-in clears only this app's Windows-disabled marker.
            remove_value(FOLDER_APPROVED,link.name)
            remove_legacy()
        else:
            link.unlink(missing_ok=True)
            remove_value(FOLDER_APPROVED,link.name)
            remove_legacy()
        return state()

def migrate():
    """Move an existing opt-in once; never re-enable a Windows-disabled entry."""
    if os.name!='nt' or winreg is None:return
    with LOCK:
        link=shortcut_path();legacy=legacy_registered()
        if link.is_file():
            marker=ROOT/'.runtime/startup-launcher.txt'
            try:current=marker.read_text(encoding='utf-8')
            except FileNotFoundError:current=''
            if current!=launcher_stamp():
                write_shortcut(link)
                marker.write_text(launcher_stamp(),encoding='utf-8')
            if legacy:remove_legacy()
        elif legacy and not disabled(APPROVED):set_enabled(True)
