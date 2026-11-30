"""Extracting a real game icon from a Windows executable (.exe).

The agent reads the first embedded icon of the game's `.exe` via Win32
(`ExtractIconW` + `GetIconInfo` + `GetDIBits` rendering into a 32-bit DIB)
and returns a small PNG. Pillow (already a dependency) encodes the PNG.

Everything is best-effort: on any failure `None` is returned and callers fall
back to a generated monogram / default icon. Nothing here raises.
"""

from __future__ import annotations

import base64
import ctypes
import io
import logging
import sys
from ctypes import wintypes

LOG = logging.getLogger(__name__)

# Output icon size (px). Game icons are downscaled to this.
ICON_SIZE = 32

# PNG data URI prefix.
_DATA_URI_PREFIX = "data:image/png;base64,"

_WINDOWS = sys.platform == "win32"


class _ICONINFO(ctypes.Structure):
    _fields_ = [
        ("fIcon", wintypes.BOOL),
        ("xHotspot", wintypes.DWORD),
        ("yHotspot", wintypes.DWORD),
        ("hbmMask", wintypes.HBITMAP),
        ("hbmColor", wintypes.HBITMAP),
    ]


class _BITMAP(ctypes.Structure):
    _fields_ = [
        ("bmType", wintypes.LONG),
        ("bmWidth", wintypes.LONG),
        ("bmHeight", wintypes.LONG),
        ("bmWidthBytes", wintypes.LONG),
        ("bmPlanes", wintypes.WORD),
        ("bmBitsPixel", wintypes.WORD),
        ("bmBits", wintypes.LPVOID),
    ]


class _BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD),
        ("biWidth", wintypes.LONG),
        ("biHeight", wintypes.LONG),
        ("biPlanes", wintypes.WORD),
        ("biBitCount", wintypes.WORD),
        ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD),
        ("biXPelsPerMeter", wintypes.LONG),
        ("biYPelsPerMeter", wintypes.LONG),
        ("biClrUsed", wintypes.DWORD),
        ("biClrImportant", wintypes.DWORD),
    ]


def extract_exe_icon_png(exe_path: str, size: int = ICON_SIZE) -> bytes | None:
    """Returns PNG bytes of the executable's first embedded icon, or None."""
    if not _WINDOWS or not exe_path:
        return None
    try:
        return _extract_exe_icon_png_win32(exe_path, size)
    except Exception:
        LOG.debug("Icon extraction failed for %s", exe_path, exc_info=True)
        return None


def icon_data_uri(exe_path: str, size: int = ICON_SIZE) -> str | None:
    """`extract_exe_icon_png` as a `data:image/png;base64,...` URI, or None."""
    png = extract_exe_icon_png(exe_path, size)
    if not png:
        return None
    return _DATA_URI_PREFIX + base64.b64encode(png).decode("ascii")


def _extract_exe_icon_png_win32(exe_path: str, size: int) -> bytes | None:
    from PIL import Image

    shell32 = ctypes.windll.shell32
    user32 = ctypes.windll.user32
    gdi32 = ctypes.windll.gdi32

    shell32.ExtractIconW.restype = wintypes.HICON
    shell32.ExtractIconW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT]
    user32.GetIconInfo.argtypes = [wintypes.HICON, ctypes.POINTER(_ICONINFO)]
    user32.GetIconInfo.restype = wintypes.BOOL
    user32.DrawIconEx.argtypes = [
        wintypes.HDC,
        ctypes.c_int,
        ctypes.c_int,
        wintypes.HICON,
        ctypes.c_int,
        ctypes.c_int,
        wintypes.UINT,
        wintypes.HBRUSH,
        wintypes.UINT,
    ]
    user32.DrawIconEx.restype = wintypes.BOOL
    user32.GetDC.restype = wintypes.HDC
    user32.GetDC.argtypes = [wintypes.HWND]
    user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
    user32.DestroyIcon.argtypes = [wintypes.HICON]
    gdi32.GetObjectW.argtypes = [wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID]
    gdi32.GetObjectW.restype = ctypes.c_int
    gdi32.CreateCompatibleDC.restype = wintypes.HDC
    gdi32.CreateCompatibleDC.argtypes = [wintypes.HDC]
    gdi32.CreateDIBSection.restype = wintypes.HBITMAP
    gdi32.CreateDIBSection.argtypes = [
        wintypes.HDC,
        ctypes.c_void_p,
        wintypes.UINT,
        ctypes.POINTER(ctypes.c_void_p),
        wintypes.HANDLE,
        wintypes.DWORD,
    ]
    gdi32.SelectObject.restype = wintypes.HGDIOBJ
    gdi32.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
    gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
    gdi32.DeleteDC.argtypes = [wintypes.HDC]

    hicon = shell32.ExtractIconW(None, exe_path, 0)
    # 0 = no icon, 1 = file not found.
    if not hicon or hicon == 1:
        return None

    try:
        info = _ICONINFO()
        if not user32.GetIconInfo(hicon, ctypes.byref(info)):
            return None
        try:
            bitmap = _BITMAP()
            if not gdi32.GetObjectW(info.hbmColor, ctypes.sizeof(_BITMAP), ctypes.byref(bitmap)):
                return None
            width = int(bitmap.bmWidth)
            height = int(bitmap.bmHeight)
            if width <= 0 or height <= 0:
                return None

            hdc_screen = user32.GetDC(None)
            hdc_mem = gdi32.CreateCompatibleDC(hdc_screen)
            header = _BITMAPINFOHEADER()
            header.biSize = ctypes.sizeof(_BITMAPINFOHEADER)
            header.biWidth = width
            header.biHeight = -height  # top-down
            header.biPlanes = 1
            header.biBitCount = 32
            header.biCompression = 0  # BI_RGB
            bits = ctypes.c_void_p()
            dib = gdi32.CreateDIBSection(hdc_mem, ctypes.byref(header), 0, ctypes.byref(bits), None, 0)
            previous = gdi32.SelectObject(hdc_mem, dib)
            try:
                # DI_NORMAL = 3
                user32.DrawIconEx(hdc_mem, 0, 0, hicon, width, height, 0, None, 3)
                raw = ctypes.string_at(bits, width * height * 4)
            finally:
                gdi32.SelectObject(hdc_mem, previous)
                gdi32.DeleteObject(dib)
                gdi32.DeleteDC(hdc_mem)
                user32.ReleaseDC(None, hdc_screen)

            image = Image.frombuffer("RGBA", (width, height), raw, "raw", "BGRA", 0, 1)
            # Icons without a real alpha channel come back fully transparent.
            alpha = image.getchannel("A")
            if alpha.getextrema() == (0, 0):
                image.putalpha(255)
            if image.size != (size, size):
                image = image.resize((size, size), Image.Resampling.LANCZOS)

            buffer = io.BytesIO()
            image.save(buffer, format="PNG")
            return buffer.getvalue()
        finally:
            if info.hbmColor:
                gdi32.DeleteObject(info.hbmColor)
            if info.hbmMask:
                gdi32.DeleteObject(info.hbmMask)
    finally:
        user32.DestroyIcon(hicon)
