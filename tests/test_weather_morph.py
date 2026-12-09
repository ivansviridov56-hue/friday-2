"""Tests for Russian city morphology, prepositional inflection and candidate ordering."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from friday.weather_morph import (
    city_candidates,
    city_prepositional,
    normalize_city_name,
    prep_in,
    title_city,
)
from tests.datasets.weather_cities_table import CITY_MORPH_TABLE

FIXTURE_PATH = Path(__file__).resolve().parent / "fixtures" / "open_meteo_geocoding.json"


def test_city_table_has_at_least_150_cities() -> None:
    assert len(CITY_MORPH_TABLE) >= 150


@pytest.mark.parametrize(("raw_input", "expected_nom", "expected_prep"), CITY_MORPH_TABLE)
def test_normalize_city_name_table(
    raw_input: str, expected_nom: str, expected_prep: str
) -> None:
    assert normalize_city_name(raw_input) == expected_nom


@pytest.mark.parametrize(("raw_input", "expected_nom", "expected_prep"), CITY_MORPH_TABLE)
def test_city_prepositional_table(
    raw_input: str, expected_nom: str, expected_prep: str
) -> None:
    phrase = f"{prep_in(expected_nom)} {city_prepositional(expected_nom)}"
    assert phrase == expected_prep


def test_title_city_preserves_particles_and_hyphens() -> None:
    assert title_city("ростов-на-дону") == "Ростов-на-Дону"
    assert title_city("комсомольск-на-амуре") == "Комсомольск-на-Амуре"
    assert title_city("рио-де-жанейро") == "Рио-де-Жанейро"
    assert title_city("нижний тагил") == "Нижний Тагил"


def test_city_candidates_order_no_bogus_stems_and_user_aliases() -> None:
    sochi = city_candidates("в Сочи")
    assert sochi == ["Сочи"]
    assert "Сочь" not in sochi
    assert "Соча" not in sochi
    assert "Соч" not in sochi

    ufa = city_candidates("в Уфе")
    assert ufa[0] == "Уфа"

    kazan = city_candidates("Казани")
    assert kazan[0] == "Казань"

    minsk = city_candidates("в Минске")
    assert minsk[0] == "Минск"
    assert "Минскь" not in minsk

    # Built-in public abbreviations and saved city stem matches.
    assert city_candidates("Питере")[0] == "Санкт-Петербург"
    assert city_candidates("РНД")[0] == "Ростов-на-Дону"
    assert city_candidates("Мозыре", saved_cities=("Мозырь",))[0] == "Мозырь"

    # Custom user aliases (from data/settings.json) take precedence without hardcoding.
    assert city_candidates("домой", aliases={"домой": "Брест"})[0] == "Брест"
    assert city_candidates("   ") == []


def test_open_meteo_fixture_avoids_false_hits_on_real_responses() -> None:
    if not FIXTURE_PATH.exists():
        pytest.skip("fixture file not generated yet")
    snapshots = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    for query, expected_city in (("в Сочи", "Сочи"), ("в Орле", "Орёл"), ("в Москве", "Москва")):
        candidates = city_candidates(query)
        assert candidates[0] == expected_city
        results = snapshots[candidates[0]]["results"]
        assert results[0]["name"] == expected_city
