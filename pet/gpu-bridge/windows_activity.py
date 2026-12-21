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


def fullscreen_signal():
    state = ctypes.c_int()
    shell_signals = {2: 'shell_busy', 3: 'direct3d_fullscreen', 4: 'presentation_mode'}
    if ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(state)) == 0 and state.value in shell_signals:
        return shell_signals[state.value]

    user = ctypes.windll.user32
    user.GetForegroundWindow.restype = wintypes.HWND
    user.GetShellWindow.restype = wintypes.HWND
    user.GetDesktopWindow.restype = wintypes.HWND
    window = user.GetForegroundWindow()
    if not window or window == user.GetShellWindow() or window == user.GetDesktopWindow():
        return None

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
    covers_monitor = (bounds.left <= area.left + border and bounds.top <= area.top + border
                      and bounds.right >= area.right - border and bounds.bottom >= area.bottom - border)
    return 'window_covers_monitor' if covers_monitor else None


class ProcessEntry(ctypes.Structure):
    _fields_ = [
        ("size", wintypes.DWORD), ("usage", wintypes.DWORD), ("pid", wintypes.DWORD),
        ("heap", ctypes.c_size_t), ("module", wintypes.DWORD), ("threads", wintypes.DWORD),
        ("parent", wintypes.DWORD), ("priority", wintypes.LONG), ("flags", wintypes.DWORD),
        ("executable", wintypes.WCHAR * 260),
    ]


def process_names():
    """Take one native snapshot. Never retain command lines, titles or paths."""
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    snapshot = kernel.CreateToolhelp32Snapshot
    snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    snapshot.restype = wintypes.HANDLE
    first = kernel.Process32FirstW
    next_process = kernel.Process32NextW
    for operation in (first, next_process):
        operation.argtypes = [wintypes.HANDLE, ctypes.POINTER(ProcessEntry)]
        operation.restype = wintypes.BOOL
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = snapshot(2, 0)  # TH32CS_SNAPPROCESS
    if handle == ctypes.c_void_p(-1).value or not handle:
        raise OSError("process_snapshot_unavailable")
    try:
        entry = ProcessEntry()
        entry.size = ctypes.sizeof(entry)
        if not first(handle, ctypes.byref(entry)):
            raise OSError("process_snapshot_unavailable")
        names = {entry.executable.casefold()}
        while next_process(handle, ctypes.byref(entry)):
            names.add(entry.executable.casefold())
        if ctypes.get_last_error() != 18:  # ERROR_NO_MORE_FILES
            raise OSError("process_snapshot_incomplete")
        return names
    finally:
        kernel.CloseHandle(handle)


def input_desktop_available():
    """The normal interactive desktop must be accessible in the calling session."""
    user = ctypes.windll.user32
    user.OpenInputDesktop.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    user.OpenInputDesktop.restype = wintypes.HANDLE
    user.CloseDesktop.argtypes = [wintypes.HANDLE]
    user.GetUserObjectInformationW.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p,
                                                wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)]
    desktop = user.OpenInputDesktop(0, False, 0x0001)  # DESKTOP_READOBJECTS
    if not desktop:
        return False
    try:
        name = ctypes.create_unicode_buffer(256)
        if not user.GetUserObjectInformationW(desktop, 2, name, ctypes.sizeof(name), None):
            return False
        return name.value.casefold() == "default"
    finally:
        user.CloseDesktop(desktop)


def foreground_edge_covers_monitor():
    """Recognize only the installed Edge executable covering its monitor."""
    from pathlib import PureWindowsPath
    user, kernel = ctypes.windll.user32, ctypes.windll.kernel32
    user.GetForegroundWindow.restype = wintypes.HWND
    user.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    window = user.GetForegroundWindow()
    if not window:
        return False
    pid = wintypes.DWORD()
    user.GetWindowThreadProcessId(window, ctypes.byref(pid))
    kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = kernel.OpenProcess(0x1000, False, pid.value)
    if not handle:
        return False
    try:
        size = wintypes.DWORD(32768)
        name = ctypes.create_unicode_buffer(size.value)
        if not kernel.QueryFullProcessImageNameW(handle, 0, name, ctypes.byref(size)):
            return False
    finally:
        kernel.CloseHandle(handle)
    path = PureWindowsPath(name.value)
    import os
    roots = [os.environ.get('ProgramFiles(x86)'), os.environ.get('ProgramFiles')]
    if not any(root and path == PureWindowsPath(root) / 'Microsoft/Edge/Application/msedge.exe' for root in roots):
        return False
    user.MonitorFromWindow.restype = wintypes.HMONITOR
    user.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
    user.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    user.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.POINTER(MonitorInfo)]
    info, bounds = MonitorInfo(), wintypes.RECT()
    info.size = ctypes.sizeof(info)
    if not user.GetMonitorInfoW(user.MonitorFromWindow(window, 2), ctypes.byref(info)) or not user.GetWindowRect(window, ctypes.byref(bounds)):
        return False
    area = info.monitor
    return (user.GetForegroundWindow() == window and bounds.left <= area.left + 2 and bounds.top <= area.top + 2
            and bounds.right >= area.right - 2 and bounds.bottom >= area.bottom - 2)
