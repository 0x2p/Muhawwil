"""Present the translucent dark wheel directly to the Windows compositor."""
import ctypes as C
from ctypes import wintypes as W

from PIL import Image, ImageChops


def translucent_surface(image):
    """Dark translucent material with sharper, more opaque lettering and edges."""
    alpha = image.getchannel('A')
    # Dark, neutral fills use less coverage than raised details and white text.
    ramp = image.convert('L').point(lambda value: min(255, max(156, 156 + (value - 33) * 2)))
    image = image.copy()
    image.putalpha(ImageChops.multiply(alpha, ramp))
    return image


class BitmapHeader(C.Structure):
    _fields_ = [('size', W.DWORD), ('width', W.LONG), ('height', W.LONG),
                ('planes', W.WORD), ('bits', W.WORD), ('compression', W.DWORD),
                ('size_image', W.DWORD), ('x', W.LONG), ('y', W.LONG),
                ('colors_used', W.DWORD), ('colors_important', W.DWORD)]


class Blend(C.Structure):
    _fields_ = [(name, C.c_ubyte) for name in ('operation', 'flags', 'opacity', 'format')]


class WheelCompositor:
    def __init__(self, window):
        self.window = window
        self.active = False
        self.surface = None
        self.opacity = 1
        user = self.user = C.WinDLL('user32', use_last_error=True)
        gdi = self.gdi = C.WinDLL('gdi32', use_last_error=True)
        user.GetAncestor.argtypes = [W.HWND, W.UINT]
        user.GetAncestor.restype = W.HWND
        window.update_idletasks()
        self.hwnd = user.GetAncestor(window.winfo_id(), 2)
        self.get_style = user.GetWindowLongW
        self.get_style.argtypes = [W.HWND, C.c_int]
        self.set_style = user.SetWindowLongW
        self.set_style.argtypes = [W.HWND, C.c_int, W.LONG]
        user.UpdateLayeredWindow.argtypes = [W.HWND, W.HDC, C.POINTER(W.POINT),
            C.POINTER(W.SIZE), W.HDC, C.POINTER(W.POINT), W.DWORD, C.POINTER(Blend), W.DWORD]
        gdi.CreateCompatibleDC.argtypes = [W.HDC]
        gdi.CreateCompatibleDC.restype = W.HDC
        gdi.CreateDIBSection.argtypes = [W.HDC, C.POINTER(BitmapHeader), W.UINT,
            C.POINTER(C.c_void_p), W.HANDLE, W.DWORD]
        gdi.CreateDIBSection.restype = W.HBITMAP
        gdi.SelectObject.argtypes = [W.HDC, W.HANDLE]
        gdi.SelectObject.restype = W.HANDLE
        gdi.DeleteObject.argtypes = [W.HANDLE]
        gdi.DeleteDC.argtypes = [W.HDC]

    def configure(self, enabled):
        if enabled and not self.active:
            self.window.attributes('-alpha', 1.0)
            self.window.attributes('-transparentcolor', '')
            style = self.get_style(self.hwnd, -20)
            # Reset Tk's color-key mode before switching to per-pixel alpha.
            self.set_style(self.hwnd, -20, style & ~0x80000)
            self.set_style(self.hwnd, -20, style | 0x80000)
            self.active = True
        elif not enabled and self.active:
            self.surface = None
            self.window.attributes('-transparentcolor', '#010203')
            self.active = False
        return self.active

    def paint(self, image):
        self.surface = translucent_surface(image)
        return self.present()

    def present(self, opacity=None):
        if opacity is not None:
            self.opacity = opacity
        if not self.active or self.surface is None:
            return False
        img = self.surface
        width, height = img.size
        red, green, blue, alpha = img.convert('RGBa').split()
        pixels = Image.merge('RGBA', (blue, green, red, alpha)).tobytes()
        header = BitmapHeader(C.sizeof(BitmapHeader), width, -height, 1, 32)
        dc = self.gdi.CreateCompatibleDC(None)
        if not dc:
            return False
        bits = C.c_void_p()
        bitmap = self.gdi.CreateDIBSection(dc, C.byref(header), 0, C.byref(bits), None, 0)
        previous = None
        try:
            if not bitmap or not bits.value:
                return False
            previous = self.gdi.SelectObject(dc, bitmap)
            C.memmove(bits, pixels, len(pixels))
            size, origin = W.SIZE(width, height), W.POINT(0, 0)
            blend = Blend(0, 0, round(255 * self.opacity), 1)
            return bool(self.user.UpdateLayeredWindow(self.hwnd, None, None, C.byref(size),
                dc, C.byref(origin), 0, C.byref(blend), 2))
        finally:
            if previous:
                self.gdi.SelectObject(dc, previous)
            if bitmap:
                self.gdi.DeleteObject(bitmap)
            self.gdi.DeleteDC(dc)
