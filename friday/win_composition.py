"""Low-level WinRT / Direct2D COM helpers for Windows.UI.Composition paths."""

from __future__ import annotations

import ctypes
import struct
import uuid
from collections.abc import Sequence
from ctypes import (
    POINTER,
    byref,
    c_float,
    c_int,
    c_long,
    c_ubyte,
    c_uint32,
    c_uint64,
    c_ulong,
    c_void_p,
)
from typing import Any

E_NOINTERFACE = -2147467262
E_POINTER = -2147467261

_IID_IUNKNOWN = uuid.UUID("00000000-0000-0000-c000-000000000046").bytes_le
_IID_IINSPECTABLE = uuid.UUID("af86e2e0-b12d-4c6a-9c5a-d7aa65101e90").bytes_le
_IID_GEO_SOURCE_2D = uuid.UUID("caff7902-670c-4181-a624-da977203b845").bytes_le
_IID_GEO_SOURCE_INTEROP = uuid.UUID("0657af73-53fd-47cf-84ff-c8492d2a80a3").bytes_le

IID_D2D1_FACTORY = "06152247-6f50-465a-9245-118bfd3b6007"
IID_COMPOSITOR = "b403ca50-7f8c-4e83-985f-cc45060036d8"
IID_COMPOSITOR3 = "c9dd8ef0-6eb1-4e3c-a658-675d9c64d4ab"
IID_COMPOSITOR5 = "48ea31ad-7fcd-4076-a79c-90cc4b852c9b"
IID_COMPOSITOR6 = "7a38b2bd-cec8-4eeb-830f-d8d07aedebc3"
IID_COMPOSITOR_WP = "0d8fb190-f122-5b8d-9fdd-543b0d8eb7f3"
IID_DESKTOP_INTEROP = "29e691fa-4567-4dca-b319-d0f207eb6807"
IID_PATH_FACTORY = "9c1e8c6a-0f33-4751-9437-eb3fb9d3ab07"
IID_COMPOSITION_TARGET = "a1bea8ba-d726-4663-8129-6b5e7927ffa6"
IID_VISUAL = "117e202d-a859-4c89-873b-c2aa566788e3"
IID_SPRITE_VISUAL = "08e05581-1ad1-4f97-9757-402d76e4233b"
IID_PATH_GEOMETRY = "0b6a417e-2c77-4c23-af5e-6304c147bb61"
IID_GEOMETRY = "e985217c-6a17-4207-abd8-5fd3dd612a9d"
IID_CLIP = "1ccd2a52-cfc7-4ace-9983-146bb8eb6a3c"
IID_BRUSH = "ab0d7608-30c0-40e9-b568-b60a6bd1fb46"


class Guid(ctypes.Structure):
    _fields_ = [("d", c_ubyte * 16)]


def make_guid(text: str) -> Guid:
    return Guid.from_buffer_copy(uuid.UUID(text).bytes_le)


def nonnull(value: int | None, label: str) -> int:
    if not value:
        raise OSError(f"{label} failed")
    return int(value)


def vt(ptr: int, idx: int, restype: Any, *argtypes: Any) -> Any:
    tbl = ctypes.cast(ptr, POINTER(POINTER(c_void_p))).contents
    return ctypes.WINFUNCTYPE(restype, c_void_p, *argtypes)(tbl[idx])


def qi(ptr: int, iid_text: str) -> int:
    out = c_void_p()
    g = make_guid(iid_text)
    hr = vt(ptr, 0, c_long, c_void_p, POINTER(c_void_p))(ptr, byref(g), byref(out))
    if hr < 0:
        raise OSError(f"QueryInterface {iid_text} failed: {hr:#x}")
    return nonnull(out.value, f"QueryInterface {iid_text}")


def rel(ptr: int | None) -> None:
    if ptr:
        vt(ptr, 2, c_ulong)(ptr)


def pack_vec2(x: float, y: float) -> int:
    return int.from_bytes(struct.pack("<ff", float(x), float(y)), "little")


def build_d2d_path(
    factory_ptr: int, pts: Sequence[tuple[float, float]]
) -> tuple[int, int | None]:
    pg = c_void_p()
    hr = vt(factory_ptr, 10, c_long, POINTER(c_void_p))(factory_ptr, byref(pg))
    if hr < 0 or not pg.value:
        return hr, None
    pg_ptr = int(pg.value)
    sink = c_void_p()
    hr = vt(pg_ptr, 17, c_long, POINTER(c_void_p))(pg_ptr, byref(sink))
    if hr < 0 or not sink.value:
        rel(pg_ptr)
        return hr, None
    sink_ptr = int(sink.value)
    arr = (c_float * (2 * len(pts)))()
    for i, (x, y) in enumerate(pts):
        arr[2 * i] = float(x)
        arr[2 * i + 1] = float(y)
    vt(sink_ptr, 5, None, c_uint64, c_int)(sink_ptr, pack_vec2(pts[0][0], pts[0][1]), 0)
    vt(sink_ptr, 6, None, c_void_p, c_uint32)(
        sink_ptr, ctypes.cast(arr, c_void_p), len(pts)
    )
    vt(sink_ptr, 8, None, c_int)(sink_ptr, 1)
    vt(sink_ptr, 9, c_long)(sink_ptr)
    rel(sink_ptr)
    return 0, pg_ptr


class GeoSource:
    """Minimal WinRT IGeometrySource2D + IGeometrySource2DInterop wrapper over points."""

    def __init__(self, combase: Any, d2d_factory: int) -> None:
        self.pts: list[tuple[float, float]] = [(0.0, 0.0), (10.0, 0.0), (10.0, 10.0)]
        self._ref = 1
        qi_t = ctypes.WINFUNCTYPE(c_long, c_void_p, c_void_p, POINTER(c_void_p))
        add_t = ctypes.WINFUNCTYPE(c_ulong, c_void_p)
        rel_t = ctypes.WINFUNCTYPE(c_ulong, c_void_p)
        gi_t = ctypes.WINFUNCTYPE(
            c_long, c_void_p, POINTER(c_uint32), POINTER(c_void_p)
        )
        gr_t = ctypes.WINFUNCTYPE(c_long, c_void_p, POINTER(c_void_p))
        gt_t = ctypes.WINFUNCTYPE(c_long, c_void_p, POINTER(c_int))
        gg_t = ctypes.WINFUNCTYPE(c_long, c_void_p, POINTER(c_void_p))
        tg_t = ctypes.WINFUNCTYPE(c_long, c_void_p, c_void_p, POINTER(c_void_p))

        def _qi(_this, riid, ppv):
            raw = ctypes.string_at(riid, 16)
            if raw in (_IID_IUNKNOWN, _IID_IINSPECTABLE, _IID_GEO_SOURCE_2D):
                ppv[0] = self.p1
                self._ref += 1
                return 0
            if raw == _IID_GEO_SOURCE_INTEROP:
                ppv[0] = self.p2
                self._ref += 1
                return 0
            ppv[0] = 0
            return E_NOINTERFACE

        def _add(_this):
            self._ref += 1
            return self._ref

        def _release(_this):
            self._ref -= 1
            return self._ref

        def _gi(_this, cnt, iids):
            cnt[0] = 0
            iids[0] = 0
            return 0

        def _gr(_this, hs):
            h = c_void_p()
            combase.WindowsCreateString("Friday.Geo", 10, byref(h))
            hs[0] = h.value or 0
            return 0

        def _gt(_this, tl):
            tl[0] = 0
            return 0

        def _gg(_this, out):
            hr, pg = build_d2d_path(d2d_factory, self.pts)
            out[0] = pg or 0
            return hr

        def _tg(_this, fac, out):
            if not fac:
                out[0] = 0
                return E_POINTER
            hr, pg = build_d2d_path(int(fac), self.pts)
            out[0] = pg or 0
            return hr

        self._cbs = [
            qi_t(_qi),
            add_t(_add),
            rel_t(_release),
            gi_t(_gi),
            gr_t(_gr),
            gt_t(_gt),
            gg_t(_gg),
            tg_t(_tg),
        ]
        self._vt1 = (c_void_p * 6)(
            *[ctypes.cast(self._cbs[i], c_void_p) for i in range(6)]
        )
        self._vt2 = (c_void_p * 5)(
            *[ctypes.cast(self._cbs[i], c_void_p) for i in (0, 1, 2, 6, 7)]
        )
        self._obj = (c_void_p * 2)(
            ctypes.addressof(self._vt1), ctypes.addressof(self._vt2)
        )
        self.p1 = ctypes.addressof(self._obj)
        self.p2 = self.p1 + ctypes.sizeof(c_void_p)
