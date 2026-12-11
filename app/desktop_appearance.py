"""Keep the Windows caption aligned with the application's two appearances."""
import ctypes
from ctypes import wintypes
import sys


def apply_caption(window, theme):
    if sys.platform != 'win32' or sys.getwindowsversion().build < 22000:
        return
    native = window.native
    if native is None or native.IsDisposed:
        return
    from System import Action

    def update():
        hwnd = wintypes.HWND(native.Handle.ToInt64())
        dark = theme == 'dark'
        attributes = {38: 1, 20: int(dark),
                      35: 0x0E0C0C if dark else 0xF8F7F7,
                      36: 0xF5F3F3 if dark else 0x262323}
        for attribute, value in attributes.items():
            data = ctypes.c_int(value)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attribute, ctypes.byref(data), ctypes.sizeof(data))

    if native.InvokeRequired:
        native.Invoke(Action(update))
    else:
        update()
