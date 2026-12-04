"""Windows-only window tweaks. The window is frameless and fully transparent outside the
QML rounded rectangle, so we must NOT extend the DWM frame / enable a system backdrop:
DWM would paint (and round at its own 8px radius) the whole window rect, which shows up as
square, mismatched corners behind our 16px curve."""
import ctypes
import sys


def apply_backdrop(hwnd: int) -> None:
    if sys.platform != "win32":
        return
    dwm = ctypes.windll.dwmapi

    def set_attr(attr: int, value: int) -> None:
        v = ctypes.c_int(value)
        dwm.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(v), ctypes.sizeof(v))

    set_attr(20, 1)  # DWMWA_USE_IMMERSIVE_DARK_MODE
    set_attr(33, 1)  # DWMWA_WINDOW_CORNER_PREFERENCE = do not round (QML draws the curve)
