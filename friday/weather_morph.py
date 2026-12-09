"""Russian morphology, case normalization and prepositional inflection for city names."""
from __future__ import annotations

import re
import threading
from collections.abc import Mapping, Sequence
from functools import lru_cache
from typing import Any

import pymorphy3

from friday.weather_morph_data import (
    BUILT_IN_ALIASES,
    INDECLINABLE_O_SUFFIXES,
    LOWER_PARTICLES,
    NOM_OVERRIDES,
    PREP_OVERRIDES,
)

_MORPH_LOCK = threading.Lock()
_MORPH: pymorphy3.MorphAnalyzer | None = None

_PUNCT_RE = re.compile(r"[^\w\s-]+", re.UNICODE)
_SPACE_RE = re.compile(r"\s+")
_IN_PREFIX_RE = re.compile(r"^(?:во|в)\s+", re.IGNORECASE)


def _morph() -> pymorphy3.MorphAnalyzer:
    global _MORPH
    if _MORPH is None:
        with _MORPH_LOCK:
            if _MORPH is None:
                _MORPH = pymorphy3.MorphAnalyzer()
    return _MORPH


def _fold(text: str) -> str:
    return text.strip().lower().replace("ё", "е")


def _clean_text(raw: str) -> str:
    text = _SPACE_RE.sub(" ", _PUNCT_RE.sub(" ", raw or "")).strip(" -")
    return _IN_PREFIX_RE.sub("", text).strip()


def title_city(name: str) -> str:
    """Capitalize city tokens cleanly while keeping internal particles lowercase."""
    tokens = _SPACE_RE.sub(" ", name.strip()).split()
    if not tokens:
        return ""
    titled_tokens: list[str] = []
    for t_idx, token in enumerate(tokens):
        parts = token.split("-")
        out_parts: list[str] = []
        for p_idx, part in enumerate(parts):
            low = part.lower()
            if (t_idx > 0 or p_idx > 0) and low in LOWER_PARTICLES:
                out_parts.append(low)
            elif part:
                out_parts.append(part[:1].upper() + part[1:].lower())
        titled_tokens.append("-".join(out_parts))
    return " ".join(titled_tokens)


def _pick_parse(
    word: str, *, prefer_nomn: bool = False, prefer_adj: bool = False
) -> Any:
    parses = _morph().parse(word)

    def score(p: Any) -> tuple[int, int, int, int, int, float]:
        pos = p.tag.POS or ""
        if prefer_adj:
            return (
                1 if pos == "ADJF" else 0,
                1 if "Geox" in p.tag else 0,
                1 if pos == "NOUN" else 0,
                1 if (prefer_nomn and "nomn" in p.tag) else 0,
                0,
                float(p.score),
            )
        return (
            1 if "Geox" in p.tag else 0,
            1 if pos == "NOUN" else 0,
            1 if pos == "ADJF" else 0,
            1 if (prefer_nomn and "nomn" in p.tag) else 0,
            1 if (not prefer_nomn and "loct" in p.tag) else 0,
            float(p.score),
            1 if ("masc" in p.tag and "Sgtm" not in p.tag) else 0,
        )
    return max(parses, key=score)


def _is_indeclinable(word: str, parse: Any) -> bool:
    low = _fold(word)
    if "Fixd" in parse.tag:
        return True
    if low.endswith(INDECLINABLE_O_SUFFIXES) and "plur" not in parse.tag:
        return True
    if low.endswith(("о", "э", "у", "ю")) and "NOUN" in parse.tag:
        return True
    if low.endswith("и") and "plur" not in parse.tag and "Pltm" not in parse.tag:
        return True
    return False


def _inflect_word(parse: Any, grammemes: set[str]) -> str | None:
    res = parse.inflect(frozenset(grammemes))
    return res.word if res is not None else None


def _preserve_yo_stem(source: str, target: str) -> str:
    """Restore 'ё' from source word when pymorphy3 dropped it on the same prefix."""
    s_low = source.lower()
    if "ё" not in s_low or "ё" in target.lower():
        return target
    idx = s_low.find("ё")
    if idx < len(target) and target[idx].lower() == "е" and s_low[:idx] == target[:idx].lower():
        return target[:idx] + "ё" + target[idx + 1 :]
    return target


@lru_cache(maxsize=512)
def normalize_city_name(raw: str) -> str:
    """Normalize a Russian city name (any case) to its nominative form."""
    cleaned = _clean_text(raw)
    if not cleaned:
        return ""
    folded = _fold(cleaned)
    if folded in BUILT_IN_ALIASES:
        return BUILT_IN_ALIASES[folded]
    if folded in NOM_OVERRIDES:
        return NOM_OVERRIDES[folded]
    if "-на-" in folded:
        idx = folded.index("-на-")
        left = normalize_city_name(cleaned[:idx])
        rest = title_city(cleaned[idx + 4 :])
        return f"{left}-на-{rest}" if left else title_city(cleaned)
    words = cleaned.split()
    if len(words) == 1:
        w = words[0]
        p = _pick_parse(w)
        if "Fixd" in p.tag:
            return title_city(w)
        if "plur" in p.tag and "Pltm" not in p.tag:
            inf = _inflect_word(p, {"nomn", "plur"})
            if inf:
                return title_city(_preserve_yo_stem(w, inf))
        return title_city(_preserve_yo_stem(w, p.normal_form))
    parses = [_pick_parse(w, prefer_adj=(i < len(words) - 1)) for i, w in enumerate(words)]
    head_idx = next(
        (i for i in range(len(words) - 1, -1, -1) if parses[i].tag.POS == "NOUN"),
        len(words) - 1,
    )
    head_p = parses[head_idx]
    is_plur = "plur" in head_p.tag or "Pltm" in head_p.tag
    head_nom = (
        _inflect_word(head_p, {"nomn", "plur"}) if is_plur else head_p.normal_form
    ) or head_p.normal_form
    gender = _pick_parse(head_nom, prefer_nomn=True).tag.gender
    out: list[str] = []
    for i, (w, p) in enumerate(zip(words, parses)):
        if w.lower() in LOWER_PARTICLES:
            out.append(w.lower())
        elif i < head_idx and p.tag.POS == "ADJF":
            gram = {"nomn", "plur"} if is_plur else ({"nomn", gender} if gender else {"nomn"})
            out.append(_preserve_yo_stem(w, _inflect_word(p, gram) or p.normal_form))
        elif i == head_idx:
            out.append(_preserve_yo_stem(w, head_nom))
        else:
            out.append(_preserve_yo_stem(w, p.normal_form))
    return title_city(" ".join(out))


@lru_cache(maxsize=512)
def city_prepositional(city: str) -> str:
    """Put a nominative city name into Russian prepositional case ('в ...')."""
    name = _SPACE_RE.sub(" ", city.strip())
    if not name:
        return ""
    folded = _fold(name)
    if folded in PREP_OVERRIDES:
        return PREP_OVERRIDES[folded]
    if "-на-" in folded:
        idx = folded.index("-на-")
        left = city_prepositional(name[:idx])
        return f"{left}{name[idx:]}" if left else name
    words = name.split()
    if len(words) == 1:
        w = words[0]
        p = _pick_parse(w, prefer_nomn=True)
        if _is_indeclinable(w, p):
            return name
        if "-" in w:
            whole = _inflect_word(p, {"loct"})
            if whole and _fold(whole) != folded:
                return title_city(_preserve_yo_stem(w, whole))
            parts = w.split("-")
            last_p = _pick_parse(parts[-1], prefer_nomn=True)
            if _is_indeclinable(parts[-1], last_p):
                return name
            inf = _inflect_word(last_p, {"loct"})
            return (
                title_city("-".join([*parts[:-1], _preserve_yo_stem(parts[-1], inf)]))
                if inf
                else name
            )
        gram = {"loct", "plur"} if ("plur" in p.tag or "Pltm" in p.tag) else {"loct"}
        inf = _inflect_word(p, gram)
        return title_city(_preserve_yo_stem(w, inf)) if inf else name
    parses = [_pick_parse(w, prefer_nomn=True, prefer_adj=(i < len(words) - 1)) for i, w in enumerate(words)]
    head_idx = next(
        (i for i in range(len(words) - 1, -1, -1) if parses[i].tag.POS == "NOUN"),
        len(words) - 1,
    )
    head_p = parses[head_idx]
    if _is_indeclinable(words[head_idx], head_p):
        return name
    is_plur = "plur" in head_p.tag or "Pltm" in head_p.tag
    gender = head_p.tag.gender
    out: list[str] = []
    for i, (w, p) in enumerate(zip(words, parses)):
        if w.lower() in LOWER_PARTICLES:
            out.append(w.lower())
        elif i < head_idx and p.tag.POS == "ADJF":
            gram = {"loct", "plur"} if is_plur else ({"loct", gender} if gender else {"loct"})
            out.append(_preserve_yo_stem(w, _inflect_word(p, gram) or w))
        elif i == head_idx:
            gram = {"loct", "plur"} if is_plur else {"loct"}
            out.append(_preserve_yo_stem(w, _inflect_word(p, gram) or w))
        else:
            out.append(w)
    return title_city(" ".join(out))


def prep_in(city: str) -> str:
    """Choose 'в' or 'во' for Russian prepositional phrasing."""
    low = city.strip().lower()
    if low.startswith("льв"):
        return "во"
    if len(low) >= 2 and low[0] in ("в", "ф") and low[1] not in "аеёиоуыэюя":
        return "во"
    return "в"


def _stem(word: str) -> str:
    low = _fold(word)
    for suffix in ("ой", "ей", "ом", "ем", "ах", "ях", "е", "и", "у", "ю", "а", "я"):
        if len(low) > 4 and low.endswith(suffix):
            return low[: -len(suffix)]
    return low


def city_candidates(
    raw_city: str,
    saved_cities: Sequence[str] = (),
    aliases: Mapping[str, str] | None = None,
) -> list[str]:
    """Build ordered geocoding candidates: aliases -> saved matches -> nominative -> raw."""
    cleaned = _clean_text(raw_city)
    if not cleaned:
        return []
    key = _fold(cleaned).replace("-", " ")
    key_hyphen = _fold(cleaned)
    candidates: list[str] = []

    def add(item: str) -> None:
        item = item.strip()
        if item and item not in candidates:
            candidates.append(item)

    if aliases:
        alias_map = {_fold(k).replace("-", " "): v for k, v in aliases.items()}
        if key in alias_map:
            add(alias_map[key])
    if key in BUILT_IN_ALIASES:
        add(BUILT_IN_ALIASES[key])
    if key_hyphen in BUILT_IN_ALIASES:
        add(BUILT_IN_ALIASES[key_hyphen])

    norm = normalize_city_name(cleaned)
    q_stem = _stem(norm or cleaned)
    for saved in saved_cities:
        s_clean = saved.strip()
        if not s_clean:
            continue
        s_norm = normalize_city_name(s_clean)
        s_stem = _stem(s_norm or s_clean)
        if _fold(s_norm) == _fold(norm) or (
            len(q_stem) >= 4
            and (s_stem == q_stem or s_stem.startswith(q_stem) or q_stem.startswith(s_stem))
        ):
            add(s_clean)

    if norm:
        add(norm)
    titled = title_city(cleaned)
    if titled and _fold(titled) != _fold(norm):
        add(titled)
    return candidates[:3]
