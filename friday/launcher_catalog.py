"""Safe catalog and settings validation for apps, websites and scenes."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
import threading
from typing import Any
from urllib.parse import urlparse

from friday.app_opener import is_safe_aumid
from friday.launcher_defaults import (
    DEFAULT_SCENES,
    DEFAULT_TARGETS,
    LaunchTarget,
    SceneSpec,
    SceneStep,
    normalize_phrase,
)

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


class LauncherCatalog:
    """Combined built-in + custom target and scene lookup with live reload."""

    def __init__(
        self,
        custom_targets: Mapping[str, Mapping[str, Any]] | None = None,
        custom_scenes: Mapping[str, Sequence[Mapping[str, Any]]] | None = None,
        custom_scene_aliases: Mapping[str, Sequence[str]] | None = None,
    ) -> None:
        self._lock = threading.RLock()
        self._targets: dict[str, LaunchTarget] = {}
        self._target_aliases: dict[str, str] = {}
        self._scenes: dict[str, SceneSpec] = {}
        self._scene_aliases: dict[str, str] = {}
        self.reload(custom_targets, custom_scenes, custom_scene_aliases)

    def reload(
        self,
        custom_targets: Mapping[str, Mapping[str, Any]] | None = None,
        custom_scenes: Mapping[str, Sequence[Mapping[str, Any]]] | None = None,
        custom_scene_aliases: Mapping[str, Sequence[str]] | None = None,
    ) -> None:
        """Atomically rebuild the catalog from defaults plus validated custom entries."""
        targets: dict[str, LaunchTarget] = {t.key: t for t in DEFAULT_TARGETS}
        target_aliases: dict[str, str] = {}
        for t in DEFAULT_TARGETS:
            self._register_target_aliases(target_aliases, t)
        if custom_targets:
            for raw_name, spec in custom_targets.items():
                norm = normalize_phrase(raw_name)
                if not norm:
                    continue
                key = f"custom:{norm}"
                label = str(spec.get("label") or raw_name)
                extra = tuple(
                    normalize_phrase(a)
                    for a in (spec.get("aliases") or ())
                    if isinstance(a, str) and normalize_phrase(a)
                )
                target = LaunchTarget(
                    key=key,
                    kind="site" if spec.get("url") else "app",
                    label=label,
                    aliases=tuple(dict.fromkeys((norm, normalize_phrase(label), *extra))),
                    exe_candidates=(str(spec["exe"]),) if spec.get("exe") else (),
                    aumid_prefixes=(str(spec["aumid"]),) if spec.get("aumid") else (),
                    url=str(spec["url"]) if spec.get("url") else None,
                    prefer_browser="yandex_browser" if spec.get("url") else None,
                )
                targets[key] = target
                self._register_target_aliases(target_aliases, target)

        scenes: dict[str, SceneSpec] = {s.key: s for s in DEFAULT_SCENES}
        scene_aliases: dict[str, str] = {}
        for s in DEFAULT_SCENES:
            self._register_scene_aliases(scene_aliases, s)
        if custom_scenes:
            for raw_name, steps_raw in custom_scenes.items():
                norm = normalize_phrase(raw_name)
                if not norm:
                    continue
                steps = tuple(
                    SceneStep(
                        kind=str(st["kind"]),
                        target=str(st.get("target") or ""),
                        percent=int(st.get("percent", 50)),
                    )
                    for st in steps_raw
                )
                if not steps:
                    continue
                key = f"custom_scene:{norm}"
                extra_raw = (custom_scene_aliases or {}).get(raw_name) or (
                    (custom_scene_aliases or {}).get(norm) or ()
                )
                extra = tuple(
                    normalize_phrase(a)
                    for a in extra_raw
                    if isinstance(a, str) and normalize_phrase(a)
                )
                scene = SceneSpec(
                    key=key,
                    label=raw_name,
                    aliases=tuple(dict.fromkeys((norm, *extra))),
                    steps=steps,
                )
                scenes[key] = scene
                self._register_scene_aliases(scene_aliases, scene)

        with self._lock:
            self._targets = targets
            self._target_aliases = target_aliases
            self._scenes = scenes
            self._scene_aliases = scene_aliases

    @staticmethod
    def _register_target_aliases(alias_map: dict[str, str], target: LaunchTarget) -> None:
        alias_map[normalize_phrase(target.key)] = target.key
        alias_map[normalize_phrase(target.label)] = target.key
        for alias in target.aliases:
            norm = normalize_phrase(alias)
            if norm:
                alias_map[norm] = target.key

    @staticmethod
    def _register_scene_aliases(alias_map: dict[str, str], scene: SceneSpec) -> None:
        alias_map[normalize_phrase(scene.key)] = scene.key
        alias_map[normalize_phrase(scene.label)] = scene.key
        for alias in scene.aliases:
            norm = normalize_phrase(alias)
            if norm:
                alias_map[norm] = scene.key

    def targets(self) -> tuple[LaunchTarget, ...]:
        with self._lock:
            return tuple(self._targets.values())

    def scenes(self) -> tuple[SceneSpec, ...]:
        with self._lock:
            return tuple(self._scenes.values())

    def get_target(self, key: str) -> LaunchTarget | None:
        with self._lock:
            return self._targets.get(key)

    def get_scene(self, key: str) -> SceneSpec | None:
        with self._lock:
            return self._scenes.get(key)

    def resolve_target(self, query: str) -> LaunchTarget | None:
        norm = normalize_phrase(query)
        if not norm:
            return None
        with self._lock:
            key = self._target_aliases.get(norm)
            if key is None and " " not in norm:
                if norm.endswith("у"):
                    key = self._target_aliases.get(norm[:-1] + "а")
                elif norm.endswith("ю"):
                    key = self._target_aliases.get(norm[:-1] + "я")
            return self._targets.get(key) if key else None

    def resolve_scene(self, query: str) -> SceneSpec | None:
        norm = normalize_phrase(query)
        if not norm:
            return None
        with self._lock:
            key = self._scene_aliases.get(norm)
            if key is None and " " not in norm:
                if norm.endswith("у"):
                    key = self._scene_aliases.get(norm[:-1] + "а")
                elif norm.endswith("ю"):
                    key = self._scene_aliases.get(norm[:-1] + "я")
            if key is None:
                for prefix in ("сцена ", "сцену ", "режим "):
                    if norm.startswith(prefix):
                        tail = norm[len(prefix) :].strip()
                        if tail:
                            key = self._scene_aliases.get(tail)
                            if key is None and " " not in tail:
                                if tail.endswith("у"):
                                    key = self._scene_aliases.get(tail[:-1] + "а")
                                elif tail.endswith("ю"):
                                    key = self._scene_aliases.get(tail[:-1] + "я")
                            if key is not None:
                                break
            return self._scenes.get(key) if key else None

    def format_custom_prompt(self) -> str:
        """Short live description of user-defined targets/scenes for the LLM prompt."""
        with self._lock:
            custom_targets = [
                t for t in self._targets.values() if t.key.startswith("custom:")
            ]
            custom_scenes = [
                s for s in self._scenes.values() if s.key.startswith("custom_scene:")
            ]
        parts: list[str] = []
        if custom_targets:
            items = []
            for t in custom_targets:
                extra = [
                    a
                    for a in t.aliases
                    if a not in {normalize_phrase(t.label), normalize_phrase(t.key.removeprefix("custom:"))}
                ]
                items.append(
                    f"{t.label} (фразы: {', '.join(extra)})" if extra else t.label
                )
            parts.append("Пользовательские программы и сайты: " + "; ".join(items) + ".")
        if custom_scenes:
            items = []
            for s in custom_scenes:
                extra = [a for a in s.aliases if a != normalize_phrase(s.label)]
                items.append(
                    f"{s.label} (фразы: {', '.join(extra)})" if extra else s.label
                )
            parts.append("Пользовательские сцены: " + "; ".join(items) + ".")
        return " ".join(parts)

