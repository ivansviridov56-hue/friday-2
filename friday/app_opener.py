"""Opens or focuses the source Windows application of a clicked notification."""

from __future__ import annotations

import ctypes
import logging
import os
import re
import sys
from ctypes import wintypes
from pathlib import Path
from typing import Callable

log = logging.getLogger(__name__)

_SAFE_AUMID = re.compile(r"^[A-Za-z0-9._!\\-]+$")
_MAX_AUMID_CHARS = 256
_SW_SHOWNORMAL = 1
_SW_RESTORE = 9
_PROCESS_QUERY_LIMITED_INFORMATION = 0x1000


def is_safe_aumid(aumid: str) -> bool:
    """Validate an AppUserModelID before handing it to Windows shell APIs."""
    clean = (aumid or "").strip()
    if not clean or len(clean) > _MAX_AUMID_CHARS:
        return False
    return _SAFE_AUMID.fullmatch(clean) is not None


def _tokens(text: str) -> list[str]:
    return [tok for tok in re.split(r"[^a-z0-9а-яё]+", text.lower()) if len(tok) >= 3]


def window_matches_app(title: str, exe_stem: str, app_name: str, aumid: str) -> bool:
    """True when a visible window likely belongs to the notification's application."""
    low_title = (title or "").lower()
    low_exe = (exe_stem or "").lower()
    low_app = (app_name or "").strip().lower()
    if low_app and len(low_app) >= 3:
        if low_app == low_exe or low_app in low_title:
            return True
    if aumid:
        head = aumid.split("!", 1)[0].split("_", 1)[0]
        for tok in _tokens(head):
            if tok in ("com", "org", "net", "app", "windows", "microsoft", "preview"):
                continue
            if tok == low_exe or tok in low_exe or tok in low_title:
                return True
    return False


def launch_apps_folder(aumid: str) -> bool:
    """Launch/focus `shell:AppsFolder\\<aumid>` if Windows resolves it (no error dialog)."""
    if sys.platform != "win32" or not is_safe_aumid(aumid):
        return False
    target = f"shell:AppsFolder\\{aumid.strip()}"
    try:
        shell32 = ctypes.WinDLL("shell32")
        ole32 = ctypes.WinDLL("ole32")
        pidl = ctypes.c_void_p()
        shell32.SHParseDisplayName.argtypes = [
            wintypes.LPCWSTR,
            ctypes.c_void_p,
            ctypes.POINTER(ctypes.c_void_p),
            wintypes.ULONG,
            ctypes.POINTER(wintypes.ULONG),
        ]
        shell32.SHParseDisplayName.restype = ctypes.c_long
        hr = shell32.SHParseDisplayName(target, None, ctypes.byref(pidl), 0, None)
        if hr != 0 or not pidl.value:
            return False
        ole32.CoTaskMemFree.argtypes = [ctypes.c_void_p]
        ole32.CoTaskMemFree(pidl)
        shell32.ShellExecuteW.argtypes = [
            wintypes.HWND,
            wintypes.LPCWSTR,
            wintypes.LPCWSTR,
            wintypes.LPCWSTR,
            wintypes.LPCWSTR,
            ctypes.c_int,
        ]
        shell32.ShellExecuteW.restype = ctypes.c_void_p
        res = shell32.ShellExecuteW(None, "open", target, None, None, _SW_SHOWNORMAL)
        return int(res or 0) > 32
    except Exception:
        log.debug("app_opener: AppsFolder launch failed", exc_info=True)
        return False


def _process_stem(kernel32: ctypes.WinDLL, pid: int) -> str:
    handle = kernel32.OpenProcess(_PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not handle:
        return ""
    try:
        buf = ctypes.create_unicode_buffer(512)
        size = wintypes.DWORD(len(buf))
        if kernel32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
            return Path(buf.value).stem
        return ""
    finally:
        kernel32.CloseHandle(handle)


def focus_matching_window(app_name: str, aumid: str) -> bool:
    """Find a visible top-level window matching `app_name`/`aumid` and focus it."""
    if sys.platform != "win32":
        return False
    try:
        user32 = ctypes.WinDLL("user32")
        kernel32 = ctypes.WinDLL("kernel32")
    except OSError:
        return False
    own_pid = os.getpid()
    found: list[int] = []

    enum_proc_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def _visit(hwnd: int, _lparam: int) -> bool:
        if not user32.IsWindowVisible(hwnd):
            return True
        if user32.GetWindow(hwnd, 4):  # GW_OWNER: skip owned helper/popup windows
            return True
        length = user32.GetWindowTextLengthW(hwnd)
        title = ""
        if length > 0:
            buf = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buf, length + 1)
            title = buf.value
        pid = wintypes.DWORD(0)
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value == own_pid:
            return True
        exe_stem = _process_stem(kernel32, pid.value) if pid.value else ""
        if window_matches_app(title, exe_stem, app_name, aumid):
            found.append(hwnd)
            return False
        return True

    user32.EnumWindows(enum_proc_type(_visit), 0)
    if not found:
        return False
    hwnd = found[0]
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, _SW_RESTORE)
    else:
        user32.ShowWindow(hwnd, _SW_SHOWNORMAL)
    user32.SetForegroundWindow(hwnd)
    return True


def open_notification_app(
    aumid: str,
    app_name: str,
    *,
    launcher: Callable[[str], bool] = launch_apps_folder,
    focuser: Callable[[str, str], bool] = focus_matching_window,
) -> bool:
    """Open or bring to front the app that posted a Windows notification."""
    if aumid and launcher(aumid):
        return True
    if app_name or aumid:
        return focuser(app_name, aumid)
    return False
