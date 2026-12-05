"""Windows.UI.Composition backdrop clipped to the live island outline.

Live-checked on Windows 11, no unit tests. No-op on non-Windows platforms or if
composition APIs are unavailable.
"""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import logging
import sys
from collections.abc import Sequence
from ctypes import (
    POINTER,
    byref,
    c_int,
    c_long,
    c_size_t,
    c_ssize_t,
    c_uint,
    c_uint32,
    c_uint64,
    c_void_p,
    c_wchar_p,
)
from typing import Any
from friday.island_shape import inset_outline
from friday.win_composition import (
    IID_BRUSH,
    IID_CLIP,
    IID_COMPOSITION_TARGET,
    IID_COMPOSITOR,
    IID_COMPOSITOR3,
    IID_COMPOSITOR5,
    IID_COMPOSITOR6,
    IID_COMPOSITOR_WP,
    IID_D2D1_FACTORY,
    IID_DESKTOP_INTEROP,
    IID_GEOMETRY,
    IID_PATH_FACTORY,
    IID_PATH_GEOMETRY,
    IID_SPRITE_VISUAL,
    IID_VISUAL,
    GeoSource,
    make_guid,
    nonnull,
    pack_vec2,
    qi,
    rel,
    vt,
)

log = logging.getLogger(__name__)

_DWMWA_USE_HOSTBACKDROPBRUSH = 17
_DWMWA_USE_IMMERSIVE_DARK_MODE = 20
_WS_POPUP = 0x80000000
_WS_EX_TRANSPARENT = 0x00000020
_IDC_ARROW = 32512
_WS_EX_LAYERED = 0x00080000
_LWA_ALPHA = 2
_WS_EX_TOOLWINDOW = 0x00000080
_WS_EX_TOPMOST = 0x00000008
_WS_EX_NOACTIVATE = 0x08000000
_WS_EX_NOREDIRECTIONBITMAP = 0x00200000
_SW_HIDE = 0
_SWP_NOSIZE = 0x0001
_SWP_NOMOVE = 0x0002
_SWP_NOACTIVATE = 0x0010
_SWP_SHOWWINDOW = 0x0040
_GW_HWNDNEXT = 2

_WNDPROC_T = ctypes.WINFUNCTYPE(c_ssize_t, c_void_p, c_uint, c_size_t, c_ssize_t)


class _DQOpts(ctypes.Structure):
    _fields_ = [("dwSize", c_uint32), ("threadType", c_int), ("apartmentType", c_int)]


class _WndClassExW(ctypes.Structure):
    _fields_ = [
        ("cbSize", c_uint),
        ("style", c_uint),
        ("lpfnWndProc", _WNDPROC_T),
        ("cbClsExtra", c_int),
        ("cbWndExtra", c_int),
        ("hInstance", c_void_p),
        ("hIcon", c_void_p),
        ("hCursor", c_void_p),
        ("hbrBackground", c_void_p),
        ("lpszMenuName", c_wchar_p),
        ("lpszClassName", c_wchar_p),
        ("hIconSm", c_void_p),
    ]


def _setup_win32() -> tuple[Any, Any, Any]:
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.GetModuleHandleW.argtypes = [c_wchar_p]
    k32.GetModuleHandleW.restype = c_void_p

    u32 = ctypes.WinDLL("user32", use_last_error=True)
    u32.DefWindowProcW.argtypes = [c_void_p, c_uint, c_size_t, c_ssize_t]
    u32.DefWindowProcW.restype = c_ssize_t
    u32.RegisterClassExW.argtypes = [c_void_p]
    u32.RegisterClassExW.restype = wt.ATOM
    u32.UnregisterClassW.argtypes = [c_wchar_p, c_void_p]
    u32.UnregisterClassW.restype = wt.BOOL
    u32.CreateWindowExW.argtypes = [
        wt.DWORD,
        c_wchar_p,
        c_wchar_p,
        wt.DWORD,
        c_int,
        c_int,
        c_int,
        c_int,
        c_void_p,
        c_void_p,
        c_void_p,
        c_void_p,
    ]
    u32.CreateWindowExW.restype = c_void_p
    u32.SetLayeredWindowAttributes.argtypes = [
        c_void_p,
        wt.COLORREF,
        ctypes.c_ubyte,
        wt.DWORD,
    ]
    u32.SetLayeredWindowAttributes.restype = wt.BOOL
    u32.SetWindowPos.argtypes = [
        c_void_p,
        c_void_p,
        c_int,
        c_int,
        c_int,
        c_int,
        wt.UINT,
    ]
    u32.SetWindowPos.restype = wt.BOOL
    u32.GetWindowRect.argtypes = [c_void_p, POINTER(wt.RECT)]
    u32.GetWindowRect.restype = wt.BOOL
    u32.GetWindow.argtypes = [c_void_p, wt.UINT]
    u32.GetWindow.restype = c_void_p
    u32.ShowWindow.argtypes = [c_void_p, c_int]
    u32.ShowWindow.restype = wt.BOOL
    u32.DestroyWindow.argtypes = [c_void_p]
    u32.DestroyWindow.restype = wt.BOOL

    dwm = ctypes.WinDLL("dwmapi", use_last_error=True)
    dwm.DwmSetWindowAttribute.argtypes = [c_void_p, wt.DWORD, c_void_p, wt.DWORD]
    dwm.DwmSetWindowAttribute.restype = c_long
    return k32, u32, dwm


class IslandBackdrop:
    """Manages a companion Windows.UI.Composition window behind the Qt island."""

    def __init__(self, view_hwnd: int, window_w: int) -> None:
        self._view_hwnd = view_hwnd
        self._window_w = max(1, int(window_w))
        self._ready = False
        self._visible = False
        self._bg_hwnd: int | None = None
        self._hinst: int | None = None
        self._class_name: str | None = None
        self._wp_cb: Any = None
        self._user32: Any = None
        self._rect: tuple[int, int, int, int] = (0, 0, 0, 0)
        self._size: tuple[int, int] = (0, 0)
        self._dpr = 1.0
        self._last_pts: list[tuple[float, float]] | None = None
        self._active_brush: int | None = None
        self._brushes: dict[str, int] = {}
        self._owned: list[int] = []
        self._dq = 0
        self._path_factory = 0
        self._path_geo_iface = 0
        self._sprite_iface = 0
        self._visual = 0
        self._geo_src: GeoSource | None = None

    def start(self) -> bool:
        if sys.platform != "win32" or self._ready:
            return self._ready
        try:
            self._init_win32()
            self._init_composition()
            self._ready = True
            return True
        except Exception:
            log.warning(
                "island backdrop unavailable, falling back to plain alpha",
                exc_info=True,
            )
            self.close()
            return False

    def _init_win32(self) -> None:
        k32, u32, dwm = _setup_win32()
        rc = wt.RECT()
        if not u32.GetWindowRect(c_void_p(self._view_hwnd), byref(rc)):
            raise OSError("GetWindowRect failed")
        px, py, pw, ph = rc.left, rc.top, rc.right - rc.left, rc.bottom - rc.top
        if pw <= 0 or ph <= 0:
            raise OSError("invalid island window rect")

        self._user32 = u32
        hinst = nonnull(k32.GetModuleHandleW(None), "GetModuleHandleW")
        self._hinst = hinst
        self._rect = (px, py, pw, ph)
        self._size = (pw, ph)
        self._dpr = pw / self._window_w
        self._wp_cb = _WNDPROC_T(lambda h, m, w, l: u32.DefWindowProcW(h, m, w, l))
        self._class_name = f"FridayIslandBackdrop_{id(self)}"
        u32.LoadCursorW.argtypes = [c_void_p, c_void_p]
        u32.LoadCursorW.restype = c_void_p
        arrow = u32.LoadCursorW(None, c_void_p(_IDC_ARROW))  # never a class without a cursor
        cls = _WndClassExW(
            cbSize=ctypes.sizeof(_WndClassExW),
            lpfnWndProc=self._wp_cb,
            hInstance=c_void_p(hinst),
            hCursor=arrow,
            lpszClassName=self._class_name,
        )
        u32.RegisterClassExW(byref(cls))

        ex = (
            _WS_EX_NOREDIRECTIONBITMAP
            | _WS_EX_LAYERED
            | _WS_EX_TOOLWINDOW
            | _WS_EX_TOPMOST
            | _WS_EX_NOACTIVATE
            | _WS_EX_TRANSPARENT
        )
        hwnd = nonnull(
            u32.CreateWindowExW(
                ex,
                self._class_name,
                "",
                _WS_POPUP,
                px,
                py,
                pw,
                ph,
                None,
                None,
                c_void_p(hinst),
                None,
            ),
            "CreateWindowExW",
        )
        self._bg_hwnd = hwnd
        u32.SetLayeredWindowAttributes(c_void_p(hwnd), 0, 255, _LWA_ALPHA)
        dwm.DwmSetWindowAttribute(
            c_void_p(hwnd), _DWMWA_USE_IMMERSIVE_DARK_MODE, byref(c_int(1)), 4
        )
        dwm.DwmSetWindowAttribute(
            c_void_p(hwnd), _DWMWA_USE_HOSTBACKDROPBRUSH, byref(c_int(1)), 4
        )

    def _init_composition(self) -> None:
        combase = ctypes.WinDLL("combase")
        combase.WindowsCreateString.argtypes = [c_wchar_p, c_uint32, POINTER(c_void_p)]
        combase.WindowsDeleteString.argtypes = [c_void_p]
        combase.RoActivateInstance.argtypes = [c_void_p, POINTER(c_void_p)]
        combase.RoGetActivationFactory.argtypes = [
            c_void_p,
            c_void_p,
            POINTER(c_void_p),
        ]

        d2d1 = ctypes.WinDLL("d2d1")
        d2d1.D2D1CreateFactory.argtypes = [c_int, c_void_p, c_void_p, POINTER(c_void_p)]
        d2d_factory = c_void_p()
        g_d2d = make_guid(IID_D2D1_FACTORY)
        d2d1.D2D1CreateFactory(0, byref(g_d2d), None, byref(d2d_factory))
        d2d_ptr = nonnull(d2d_factory.value, "D2D1CreateFactory")
        self._owned.append(d2d_ptr)

        coremsg = ctypes.WinDLL("CoreMessaging")
        coremsg.CreateDispatcherQueueController.argtypes = [_DQOpts, POINTER(c_void_p)]
        dq = c_void_p()
        hr = coremsg.CreateDispatcherQueueController(
            _DQOpts(ctypes.sizeof(_DQOpts), 2, 0), byref(dq)
        )
        if hr < 0:
            coremsg.CreateDispatcherQueueController(
                _DQOpts(ctypes.sizeof(_DQOpts), 2, 2), byref(dq)
            )
        if dq.value:
            self._dq = int(dq.value)

        hs = c_void_p()
        combase.WindowsCreateString("Windows.UI.Composition.Compositor", 33, byref(hs))
        insp = c_void_p()
        combase.RoActivateInstance(hs, byref(insp))
        combase.WindowsDeleteString(hs)
        insp_ptr = nonnull(insp.value, "Compositor")
        self._owned.append(insp_ptr)

        comp = qi(insp_ptr, IID_COMPOSITOR)
        comp3 = qi(insp_ptr, IID_COMPOSITOR3)
        comp5 = qi(insp_ptr, IID_COMPOSITOR5)
        comp6 = qi(insp_ptr, IID_COMPOSITOR6)
        desktop = qi(insp_ptr, IID_DESKTOP_INTEROP)
        self._owned.extend((comp, comp3, comp5, comp6, desktop))

        hs_pf = c_void_p()
        combase.WindowsCreateString(
            "Windows.UI.Composition.CompositionPath", 38, byref(hs_pf)
        )
        g_pf = make_guid(IID_PATH_FACTORY)
        pf = c_void_p()
        combase.RoGetActivationFactory(hs_pf, byref(g_pf), byref(pf))
        combase.WindowsDeleteString(hs_pf)
        self._path_factory = nonnull(pf.value, "CompositionPath")
        self._owned.append(self._path_factory)

        bg_hwnd = nonnull(self._bg_hwnd, "bg_hwnd")
        target = c_void_p()
        vt(desktop, 3, c_long, c_void_p, c_int, POINTER(c_void_p))(
            desktop, c_void_p(bg_hwnd), 0, byref(target)
        )
        target_ptr = nonnull(target.value, "CreateDesktopWindowTarget")
        comp_target = qi(target_ptr, IID_COMPOSITION_TARGET)
        self._owned.extend((target_ptr, comp_target))

        sprite = c_void_p()
        vt(comp, 22, c_long, POINTER(c_void_p))(comp, byref(sprite))
        sprite_ptr = nonnull(sprite.value, "CreateSpriteVisual")
        self._visual = qi(sprite_ptr, IID_VISUAL)
        self._sprite_iface = qi(sprite_ptr, IID_SPRITE_VISUAL)
        self._owned.extend((sprite_ptr, self._visual, self._sprite_iface))
        vt(self._visual, 36, c_long, c_uint64)(self._visual, pack_vec2(*self._size))

        self._init_brushes(insp_ptr, comp3)

        pg = c_void_p()
        vt(comp5, 16, c_long, POINTER(c_void_p))(comp5, byref(pg))
        pg_ptr = nonnull(pg.value, "CreatePathGeometry")
        self._path_geo_iface = qi(pg_ptr, IID_PATH_GEOMETRY)
        geom_base = qi(pg_ptr, IID_GEOMETRY)
        self._owned.extend((pg_ptr, self._path_geo_iface, geom_base))

        clip = c_void_p()
        vt(comp6, 7, c_long, c_void_p, POINTER(c_void_p))(comp6, geom_base, byref(clip))
        clip_ptr = nonnull(clip.value, "CreateGeometricClip")
        clip_base = qi(clip_ptr, IID_CLIP)
        self._owned.extend((clip_ptr, clip_base))
        vt(self._visual, 15, c_long, c_void_p)(self._visual, clip_base)
        vt(comp_target, 7, c_long, c_void_p)(comp_target, self._visual)
        self._geo_src = GeoSource(combase, d2d_ptr)

    def _init_brushes(self, insp_ptr: int, comp3: int) -> None:
        b_host = c_void_p()
        if (
            vt(comp3, 6, c_long, POINTER(c_void_p))(comp3, byref(b_host)) >= 0
            and b_host.value
        ):
            bh_ptr = int(b_host.value)
            b_iface = qi(bh_ptr, IID_BRUSH)
            self._owned.extend((bh_ptr, b_iface))
            self._brushes["host"] = b_iface
        if "host" not in self._brushes:
            raise OSError("HostBackdropBrush unavailable")
        try:
            comp_wp = qi(insp_ptr, IID_COMPOSITOR_WP)
            self._owned.append(comp_wp)
            b_wp = c_void_p()
            if (
                vt(comp_wp, 6, c_long, POINTER(c_void_p))(comp_wp, byref(b_wp)) >= 0
                and b_wp.value
            ):
                bw_ptr = int(b_wp.value)
                b_iface = qi(bw_ptr, IID_BRUSH)
                self._owned.extend((bw_ptr, b_iface))
                self._brushes["wallpaper"] = b_iface
        except OSError:
            pass

    def update(self, kind: str | None, outline: Sequence[tuple[float, float]]) -> None:
        if not self._ready or self._user32 is None or self._bg_hwnd is None:
            return
        try:
            if kind is None:
                if self._visible:
                    self._user32.ShowWindow(c_void_p(self._bg_hwnd), _SW_HIDE)
                    self._visible = False
                return
            brush = self._brushes.get(kind) or self._brushes.get("host")
            if brush is None:
                return
            if brush != self._active_brush:
                vt(self._sprite_iface, 7, c_long, c_void_p)(self._sprite_iface, brush)
                self._active_brush = brush
            px, py, pw, ph = self._sync_size()
            self._sync_clip(outline)
            self._sync_window(px, py, pw, ph)
        except Exception:
            log.warning("island backdrop update failed", exc_info=True)

    def _sync_size(self) -> tuple[int, int, int, int]:
        rc = wt.RECT()
        if not self._user32.GetWindowRect(c_void_p(self._view_hwnd), byref(rc)):
            return self._rect
        px, py, pw, ph = rc.left, rc.top, rc.right - rc.left, rc.bottom - rc.top
        if pw > 0 and ph > 0 and (pw, ph) != self._size:
            self._size = (pw, ph)
            self._dpr = pw / self._window_w
            vt(self._visual, 36, c_long, c_uint64)(self._visual, pack_vec2(pw, ph))
            self._last_pts = None
        return px, py, pw, ph

    def _sync_clip(self, outline: Sequence[tuple[float, float]]) -> None:
        shrunk = inset_outline(outline, 0.8)
        pts = [(round(x * self._dpr, 2), round(y * self._dpr, 2)) for x, y in shrunk]
        if len(pts) < 3 or pts == self._last_pts or self._geo_src is None:
            return
        self._geo_src.pts = pts
        cp = c_void_p()
        vt(self._path_factory, 6, c_long, c_void_p, POINTER(c_void_p))(
            self._path_factory, c_void_p(self._geo_src.p1), byref(cp)
        )
        if cp.value:
            cp_ptr = int(cp.value)
            vt(self._path_geo_iface, 7, c_long, c_void_p)(self._path_geo_iface, cp_ptr)
            rel(cp_ptr)
            self._last_pts = pts

    def _sync_window(self, px: int, py: int, pw: int, ph: int) -> None:
        rect = (px, py, pw, ph)
        if not self._visible or rect != self._rect:
            self._rect = rect
            self._user32.SetWindowPos(
                c_void_p(self._bg_hwnd),
                c_void_p(self._view_hwnd),
                px,
                py,
                pw,
                ph,
                _SWP_NOACTIVATE | _SWP_SHOWWINDOW,
            )
            self._visible = True
        elif (
            self._user32.GetWindow(c_void_p(self._view_hwnd), _GW_HWNDNEXT)
            != self._bg_hwnd
        ):
            self._user32.SetWindowPos(
                c_void_p(self._bg_hwnd),
                c_void_p(self._view_hwnd),
                0,
                0,
                0,
                0,
                _SWP_NOMOVE | _SWP_NOSIZE | _SWP_NOACTIVATE,
            )

    def close(self) -> None:
        self._ready = False
        self._visible = False
        if self._user32 is not None and self._bg_hwnd is not None:
            try:
                self._user32.DestroyWindow(c_void_p(self._bg_hwnd))
            except Exception:
                pass
            self._bg_hwnd = None
        if (
            self._user32 is not None
            and self._class_name is not None
            and self._hinst is not None
        ):
            try:
                self._user32.UnregisterClassW(self._class_name, c_void_p(self._hinst))
            except Exception:
                pass
        for ptr in reversed(self._owned):
            try:
                rel(ptr)
            except Exception:
                pass
        self._owned.clear()
        if self._dq:
            rel(self._dq)
            self._dq = 0
        self._brushes.clear()
        self._active_brush = None
        self._geo_src = None
