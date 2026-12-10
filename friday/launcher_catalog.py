"""Safe catalog for apps, websites and scenes (lookup, live reload, LLM hints)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
import threading
from typing import Any

from friday.launcher_defaults import (
    DEFAULT_SCENES,
    DEFAULT_TARGETS,
    LaunchTarget,
    SceneSpec,
    SceneStep,
    normalize_phrase,
)

from friday.launcher_parse import (  # noqa: F401  (re-exported for existing imports)
    MAX_ALIASES_PER_ITEM,
    MAX_CUSTOM_SCENES,
    MAX_CUSTOM_TARGETS,
    MAX_SCENE_STEPS,
    _BAD_PATH_CHARS,
    _MAX_TEXT,
    _clean_text,
    _parse_aliases,
    is_safe_exe_path,
    is_safe_http_url,
    parse_launcher_scene_aliases,
    parse_launcher_scenes,
    parse_launcher_targets,
)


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

    @staticmethod
    def _lookup_with_accusative(alias_map: Mapping[str, str], phrase: str) -> str | None:
        key = alias_map.get(phrase)
        if key is not None:
            return key
        words = phrase.split()
        if not words:
            return None
        last = words[-1]
        if last.endswith("у"):
            words[-1] = last[:-1] + "а"
        elif last.endswith("ю"):
            words[-1] = last[:-1] + "я"
        else:
            return None
        return alias_map.get(" ".join(words))

    def resolve_target(self, query: str) -> LaunchTarget | None:
        norm = normalize_phrase(query)
        if not norm:
            return None
        with self._lock:
            key = self._lookup_with_accusative(self._target_aliases, norm)
            return self._targets.get(key) if key else None

    def resolve_scene(self, query: str) -> SceneSpec | None:
        norm = normalize_phrase(query)
        if not norm:
            return None
        with self._lock:
            key = self._lookup_with_accusative(self._scene_aliases, norm)
            if key is None:
                for prefix in ("сцена ", "сцену ", "режим "):
                    if norm.startswith(prefix):
                        tail = norm[len(prefix) :].strip()
                        if tail:
                            key = self._lookup_with_accusative(self._scene_aliases, tail)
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
                skip = {normalize_phrase(t.label), normalize_phrase(t.key.removeprefix("custom:"))}
                extra = [a for a in t.aliases if a not in skip][:5]
                items.append(
                    f"{t.label} (фразы: {', '.join(extra)})" if extra else t.label
                )
            parts.append("Пользовательские программы и сайты: " + "; ".join(items) + ".")
        if custom_scenes:
            items = []
            for s in custom_scenes:
                extra = [a for a in s.aliases if a != normalize_phrase(s.label)][:5]
                items.append(
                    f"{s.label} (фразы: {', '.join(extra)})" if extra else s.label
                )
            parts.append("Пользовательские сцены: " + "; ".join(items) + ".")
        return " ".join(parts)

