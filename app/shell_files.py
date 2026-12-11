"""Tell Windows Shell about completed file writes; no input or settings changes."""
import os,ctypes as C
from pathlib import Path

def notify_created(paths):
    if os.name!='nt':return
    try:
        notify=C.WinDLL('shell32').SHChangeNotify
        notify.argtypes=[C.c_long,C.c_uint,C.c_wchar_p,C.c_wchar_p];notify.restype=None
        # SHCNF_PATHW | SHCNF_FLUSHNOWAIT: delivery begins without blocking the worker.
        flags=0x0005|0x3000
        parents=set()
        for value in paths:
            path=Path(value).absolute();notify(0x0002,flags,str(path),None);parents.add(path.parent)
        for folder in parents:notify(0x1000,flags,str(folder),None)
    except (OSError,AttributeError):pass
