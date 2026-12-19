"""Read desktop state without capturing keys, windows, or screen content."""
import ctypes
from ctypes import wintypes


class LastInput(ctypes.Structure):
    _fields_ = [("size", wintypes.UINT), ("tick", wintypes.DWORD)]


class MonitorInfo(ctypes.Structure):
    _fields_ = [
        ("size", wintypes.DWORD), ("monitor", wintypes.RECT),
        ("work", wintypes.RECT), ("flags", wintypes.DWORD),
    ]


def idle_seconds():
    tick = ctypes.windll.kernel32.GetTickCount
    tick.restype = wintypes.DWORD
    last = LastInput(ctypes.sizeof(LastInput), 0)
    if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(last)):
        raise OSError("desktop_input_unavailable")
    return ((tick() - last.tick) & 0xFFFFFFFF) / 1000


def fullscreen():
    state = ctypes.c_int()
    if ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(state)) == 0 and state.value in (2, 3, 4):
        return True

    user = ctypes.windll.user32
    user.GetForegroundWindow.restype = wintypes.HWND
    user.GetShellWindow.restype = wintypes.HWND
    user.GetDesktopWindow.restype = wintypes.HWND
    window = user.GetForegroundWindow()
    if not window or window == user.GetShellWindow() or window == user.GetDesktopWindow():
        return False

    user.MonitorFromWindow.restype = wintypes.HMONITOR
    user.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
    user.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    user.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.POINTER(MonitorInfo)]
    monitor = user.MonitorFromWindow(window, 2)
    info = MonitorInfo()
    info.size = ctypes.sizeof(info)
    bounds = wintypes.RECT()
    if not user.GetMonitorInfoW(monitor, ctypes.byref(info)) or not user.GetWindowRect(window, ctypes.byref(bounds)):
        raise OSError("desktop_bounds_unavailable")
    area = info.monitor
    border = 2
    return (bounds.left <= area.left + border and bounds.top <= area.top + border
            and bounds.right >= area.right - border and bounds.bottom >= area.bottom - border)
