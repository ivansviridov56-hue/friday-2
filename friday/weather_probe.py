"""Probe: inspect Open-Meteo geocoding on truncated stems, inflected forms and normalized cities.

Usage:
    python -m friday.weather_probe
    python -m friday.weather_probe --save-fixtures

Read-only network probe against geocoding-api.open-meteo.com (no API key).
"""
from __future__ import annotations

import json
import logging
import sys
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from friday.weather_morph import city_candidates

log = logging.getLogger(__name__)

GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
DEFAULT_FIXTURE = (
    Path(__file__).resolve().parent.parent
    / "tests"
    / "fixtures"
    / "open_meteo_geocoding.json"
)
PROBE_TERMS: tuple[str, ...] = (
    "Соч",
    "Сочь",
    "Соча",
    "Сочи",
    "Тбилис",
    "Тбилиси",
    "Уф",
    "Уфа",
    "Уфе",
    "Орле",
    "Орёл",
    "Москве",
    "Москва",
    "Казани",
    "Казань",
    "Ростове-на-Дону",
    "Ростов-на-Дону",
    "Минеральных Водах",
    "Минеральные Воды",
)


def fetch_geocoding(term: str, *, timeout: float = 6.0) -> dict[str, Any]:
    url = f"{GEOCODING_URL}?{urllib.parse.urlencode({'name': term, 'count': 3, 'language': 'ru', 'format': 'json'})}"
    req = urllib.request.Request(
        url,
        headers={"Accept": "application/json", "User-Agent": "Friday2-WeatherProbe/1.0"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main(args: list[str] | None = None) -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    argv = sys.argv[1:] if args is None else args
    snapshots: dict[str, dict[str, Any]] = {}
    for term in PROBE_TERMS:
        payload = fetch_geocoding(term)
        results = [
            {
                "name": r.get("name"),
                "country": r.get("country"),
                "latitude": r.get("latitude"),
                "longitude": r.get("longitude"),
            }
            for r in (payload.get("results") or [])
        ]
        snapshots[term] = {"results": results}
        summary = [(r["name"], r["country"]) for r in results]
        log.info("%-20s -> %s", term, summary)
    for spoken in ("в Сочи", "в Уфе", "в Орле", "в Москве", "в Казани", "в Ростове-на-Дону"):
        log.info("candidates(%r) -> %s", spoken, city_candidates(spoken))
    if "--save-fixtures" in argv:
        DEFAULT_FIXTURE.parent.mkdir(parents=True, exist_ok=True)
        DEFAULT_FIXTURE.write_text(
            json.dumps(snapshots, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        log.info("Saved fixtures to %s", DEFAULT_FIXTURE)


if __name__ == "__main__":
    main()
