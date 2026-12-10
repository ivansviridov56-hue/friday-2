"""Windows master volume control via Core Audio COM (no extra dependencies)."""

from __future__ import annotations

import ctypes
import logging
import sys
import threading
import uuid
from dataclasses import dataclass
from typing import Protocol

log = logging.getLogger(__name__)

VOLUME_STEP_PERCENT = 2
_COINIT_MULTITHREADED = 0x0
_RPC_E_CHANGED_MODE = -2147417850  # 0x80010106
_CLSCTX_ALL = 0x17
_E_RENDER = 0
_E_CONSOLE = 0


@dataclass(frozen=True)
class VolumeReading:
    percent: int
    muted: bool


class VolumeController(Protocol):
    def read(self) -> VolumeReading | None:
        """Read current master volume (0..100, muted), or None on failure."""

    def set_volume(self, percent: int, muted: bool) -> bool:
        """Set master volume (0..100) and mute state. Return True on success."""


def clamp_percent(percent: int) -> int:
    return max(0, min(100, int(percent)))


def step_volume(
    current: VolumeReading,
    action: str,
    step: int = VOLUME_STEP_PERCENT,
) -> VolumeReading | None:
    """Compute next volume state for 'up', 'down', or 'mute'."""
    if action == "mute":
        return VolumeReading(clamp_percent(current.percent), not current.muted)
    if action == "up":
        return VolumeReading(clamp_percent(current.percent + step), False)
    if action == "down":
        return VolumeReading(clamp_percent(current.percent - step), False)
    return None


class _GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", ctypes.c_ulong),
        ("Data2", ctypes.c_ushort),
        ("Data3", ctypes.c_ushort),
        ("Data4", ctypes.c_ubyte * 8),
    ]


def _guid(text: str) -> _GUID:
    u = uuid.UUID(text)
    arr = (ctypes.c_ubyte * 8)(*u.bytes[8:])
    return _GUID(u.time_low, u.time_mid, u.time_hi_version, arr)


_CLSID_MMDEVICE_ENUMERATOR = _guid("{BCDE0395-E52F-467C-8E3D-C4579291692E}")
_IID_IMMDEVICE_ENUMERATOR = _guid("{A95664D2-9614-4F35-A746-DE8DB63617E6}")
_IID_IAUDIO_ENDPOINT_VOLUME = _guid("{5CDF2C82-841E-4546-9722-0CF74078229A}")


def _com_call(ptr: ctypes.c_void_p, index: int, restype, *argtypes):
    vtable = ctypes.cast(ptr, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    proto = ctypes.WINFUNCTYPE(restype, ctypes.c_void_p, *argtypes)
    return proto(vtable[index])


def _release(ptr: ctypes.c_void_p | None) -> None:
    if ptr and ptr.value:
        try:
            _com_call(ptr, 2, ctypes.c_ulong)(ptr)
        except Exception:
            pass


class Win32VolumeController:
    """Reads and adjusts the active Windows default playback device volume."""

    def __init__(self) -> None:
        self._ole32 = ctypes.WinDLL("ole32") if sys.platform == "win32" else None
        self._lock = threading.Lock()
        self._thread_local = threading.local()
        self._ole_configured = False
        self._enum: ctypes.c_void_p | None = None
        self._endpoint: ctypes.c_void_p | None = None
        self._device_id: str | None = None

    def _ensure_com(self) -> bool:
        if self._ole32 is None:
            return False
        if not self._ole_configured:
            self._ole32.CoInitializeEx.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
            self._ole32.CoInitializeEx.restype = ctypes.c_long
            self._ole32.CoCreateInstance.argtypes = [
                ctypes.POINTER(_GUID),
                ctypes.c_void_p,
                ctypes.c_ulong,
                ctypes.POINTER(_GUID),
                ctypes.POINTER(ctypes.c_void_p),
            ]
            self._ole32.CoCreateInstance.restype = ctypes.c_long
            self._ole32.CoTaskMemFree.argtypes = [ctypes.c_void_p]
            self._ole32.CoTaskMemFree.restype = None
            self._ole_configured = True
        if not getattr(self._thread_local, "com_ready", False):
            hr = self._ole32.CoInitializeEx(None, _COINIT_MULTITHREADED)
            if hr < 0 and hr != _RPC_E_CHANGED_MODE:
                return False
            self._thread_local.com_ready = True
        if self._enum is None:
            enum_ptr = ctypes.c_void_p()
            hr = self._ole32.CoCreateInstance(
                ctypes.byref(_CLSID_MMDEVICE_ENUMERATOR),
                None,
                _CLSCTX_ALL,
                ctypes.byref(_IID_IMMDEVICE_ENUMERATOR),
                ctypes.byref(enum_ptr),
            )
            if hr < 0 or not enum_ptr.value:
                return False
            self._enum = enum_ptr
        return True

    def _get_endpoint(self) -> ctypes.c_void_p | None:
        if not self._ensure_com() or self._enum is None or self._ole32 is None:
            return None
        dev_ptr = ctypes.c_void_p()
        hr = _com_call(
            self._enum, 4, ctypes.c_long, ctypes.c_int, ctypes.c_int, ctypes.POINTER(ctypes.c_void_p)
        )(self._enum, _E_RENDER, _E_CONSOLE, ctypes.byref(dev_ptr))
        if hr < 0 or not dev_ptr.value:
            self._drop_endpoint()
            return None
        try:
            raw_id = ctypes.c_void_p()
            hr_id = _com_call(
                dev_ptr, 5, ctypes.c_long, ctypes.POINTER(ctypes.c_void_p)
            )(dev_ptr, ctypes.byref(raw_id))
            dev_id = None
            if hr_id >= 0 and raw_id.value:
                try:
                    dev_id = ctypes.wstring_at(raw_id.value)
                finally:
                    self._ole32.CoTaskMemFree(raw_id)
            if self._endpoint is not None and dev_id is not None and dev_id == self._device_id:
                return self._endpoint
            self._drop_endpoint()
            vol_ptr = ctypes.c_void_p()
            hr_act = _com_call(
                dev_ptr,
                3,
                ctypes.c_long,
                ctypes.POINTER(_GUID),
                ctypes.c_ulong,
                ctypes.c_void_p,
                ctypes.POINTER(ctypes.c_void_p),
            )(
                dev_ptr,
                ctypes.byref(_IID_IAUDIO_ENDPOINT_VOLUME),
                _CLSCTX_ALL,
                None,
                ctypes.byref(vol_ptr),
            )
            if hr_act < 0 or not vol_ptr.value:
                return None
            self._endpoint = vol_ptr
            self._device_id = dev_id
            return self._endpoint
        finally:
            _release(dev_ptr)

    def _drop_endpoint(self) -> None:
        _release(self._endpoint)
        self._endpoint = None
        self._device_id = None

    def read(self) -> VolumeReading | None:
        with self._lock:
            ep = self._get_endpoint()
            if ep is None:
                return None
            level = ctypes.c_float()
            hr_lvl = _com_call(ep, 9, ctypes.c_long, ctypes.POINTER(ctypes.c_float))(
                ep, ctypes.byref(level)
            )
            muted = ctypes.c_int()
            hr_mute = _com_call(ep, 15, ctypes.c_long, ctypes.POINTER(ctypes.c_int))(
                ep, ctypes.byref(muted)
            )
            if hr_lvl < 0 or hr_mute < 0:
                self._drop_endpoint()
                return None
            pct = clamp_percent(round(float(level.value) * 100.0))
            return VolumeReading(pct, bool(muted.value))

    def set_volume(self, percent: int, muted: bool) -> bool:
        with self._lock:
            ep = self._get_endpoint()
            if ep is None:
                return False
            scalar = clamp_percent(percent) / 100.0
            hr_lvl = _com_call(ep, 7, ctypes.c_long, ctypes.c_float, ctypes.c_void_p)(
                ep, ctypes.c_float(scalar), None
            )
            hr_mute = _com_call(ep, 14, ctypes.c_long, ctypes.c_int, ctypes.c_void_p)(
                ep, 1 if muted else 0, None
            )
            if hr_lvl < 0 or hr_mute < 0:
                self._drop_endpoint()
                return False
            return True

    def close(self) -> None:
        with self._lock:
            self._drop_endpoint()
            _release(self._enum)
            self._enum = None
