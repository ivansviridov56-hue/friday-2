"""Validation and parsing of custom launcher settings (targets, scenes, aliases)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any
from urllib.parse import urlparse

from friday.app_opener import is_safe_aumid
from friday.launcher_defaults import normalize_phrase

MAX_CUSTOM_TARGETS = 40
MAX_CUSTOM_SCENES = 20
MAX_SCENE_STEPS = 8
MAX_ALIASES_PER_ITEM = 12
_MAX_TEXT = 120
_BAD_PATH_CHARS = frozenset('<>"|?*\n\r\t')


def is_safe_http_url(url: str) -> bool:
    clean = (url or "").strip()
    if not clean or len(clean) > 512 or any(ord(c) < 32 for c in clean):
        return False
    parsed = urlparse(clean)
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def is_safe_exe_path(path: str) -> bool:
    clean = (path or "").strip()
    if not clean or len(clean) > 260:
        return False
    return not any(ord(c) < 32 or c in _BAD_PATH_CHARS for c in clean)


def _clean_text(raw: object, *, max_len: int = _MAX_TEXT) -> str:
    if not isinstance(raw, str):
        return ""
    cleaned = " ".join(raw.split())
    if not cleaned or len(cleaned) > max_len or any(ord(c) < 32 for c in cleaned):
        return ""
    return cleaned


def _parse_aliases(raw: object) -> list[str] | None:
    if raw is None or raw == "" or raw == [] or raw == ():
        return []
    if isinstance(raw, str):
        items: Sequence[object] = raw.split(",")
        skip_empty = True
    elif isinstance(raw, Sequence) and not isinstance(raw, (bytes, bytearray)):
        items = raw
        skip_empty = False
    else:
        return None
    out: list[str] = []
    seen: set[str] = set()
    for item in items:
        if not isinstance(item, str):
            return None
        cleaned = _clean_text(item, max_len=60)
        if not cleaned:
            if skip_empty or not item.strip():
                continue
            return None
        norm = normalize_phrase(cleaned)
        if not norm or norm in seen:
            continue
        seen.add(norm)
        out.append(cleaned)
        if len(out) > MAX_ALIASES_PER_ITEM:
            return None
    return out


def parse_launcher_targets(raw: object) -> dict[str, dict[str, Any]] | None:
    """Validate optional custom targets mapping from data/settings.json."""
    if not isinstance(raw, Mapping):
        return None
    out: dict[str, dict[str, Any]] = {}
    for raw_key, spec in raw.items():
        key = _clean_text(raw_key, max_len=60)
        if not key or not isinstance(spec, Mapping):
            return None
        label = _clean_text(spec.get("label") or key, max_len=60)
        url = _clean_text(spec.get("url"), max_len=512)
        exe = _clean_text(spec.get("exe"), max_len=260)
        aumid = _clean_text(spec.get("aumid"), max_len=256)
        entry: dict[str, Any] = {"label": label}
        if url:
            if not is_safe_http_url(url):
                return None
            entry["url"] = url
        elif exe:
            if not is_safe_exe_path(exe):
                return None
            entry["exe"] = exe
        elif aumid:
            if not is_safe_aumid(aumid):
                return None
            entry["aumid"] = aumid
        else:
            return None
        if "aliases" in spec and spec.get("aliases") is not None:
            aliases = _parse_aliases(spec.get("aliases"))
            if aliases is None:
                return None
            if aliases:
                entry["aliases"] = aliases
        out[key] = entry
        if len(out) > MAX_CUSTOM_TARGETS:
            return None
    return out


def parse_launcher_scenes(raw: object) -> dict[str, list[dict[str, Any]]] | None:
    """Validate optional custom scene definitions from data/settings.json."""
    if not isinstance(raw, Mapping):
        return None
    out: dict[str, list[dict[str, Any]]] = {}
    for raw_name, steps_raw in raw.items():
        name = _clean_text(raw_name, max_len=60)
        if not name or not isinstance(steps_raw, Sequence) or isinstance(steps_raw, (str, bytes)):
            return None
        steps: list[dict[str, Any]] = []
        for item in steps_raw:
            if not isinstance(item, Mapping):
                return None
            kind = str(item.get("kind") or "").strip().lower()
            if kind == "open":
                target = _clean_text(item.get("target"), max_len=60)
                if not target:
                    return None
                steps.append({"kind": "open", "target": target})
            elif kind == "volume_set":
                pct = item.get("percent")
                if isinstance(pct, bool) or not isinstance(pct, int) or not 0 <= pct <= 100:
                    return None
                steps.append({"kind": "volume_set", "percent": pct})
            elif kind == "music_pause":
                steps.append({"kind": "music_pause"})
            else:
                return None
            if len(steps) > MAX_SCENE_STEPS:
                return None
        if steps:
            out[name] = steps
        if len(out) > MAX_CUSTOM_SCENES:
            return None
    return out


def parse_launcher_scene_aliases(raw: object) -> dict[str, list[str]] | None:
    """Validate optional aliases per custom scene from data/settings.json."""
    if not isinstance(raw, Mapping):
        return None
    out: dict[str, list[str]] = {}
    for raw_name, raw_aliases in raw.items():
        name = _clean_text(raw_name, max_len=60)
        if not name:
            return None
        aliases = _parse_aliases(raw_aliases)
        if aliases is None:
            return None
        if aliases:
            out[name] = aliases
        if len(out) > MAX_CUSTOM_SCENES:
            return None
    return out
