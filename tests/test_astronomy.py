"""Расчёт координат и расстояний 2D-модели (astronomy_service.py)."""
import math
from datetime import datetime

import pytest

from services.astronomy_service import (
    AU_KM,
    AstronomyError,
    distance_between,
    distance_on_date,
    get_positions,
    mean_longitude,
    object_position,
    parse_date,
)


@pytest.fixture
def bodies(conn):
    """Все 9 объектов из БД в виде {название: строка таблицы}."""
    rows = conn.execute("SELECT * FROM celestial_objects").fetchall()
    return {row["name"]: dict(row) for row in rows}


# ---------- даты: только 1900-2100 ----------

@pytest.mark.parametrize("value", ["1900-01-01", "2100-12-31"])  # границы диапазона включены
def test_valid_dates(value):
    assert isinstance(parse_date(value), datetime)


@pytest.mark.parametrize("value", [
    "1899-12-31", "2101-01-01",  # вне диапазона модели
    "10.12.2026",                # неверный формат
])
def test_invalid_dates(value):
    with pytest.raises(AstronomyError):
        parse_date(value)


# ---------- формула L(t) = L0 + 360 * (t - t0) / T ----------

def test_longitude_at_epoch_equals_l0():
    assert mean_longitude(100.46, 365.26, 0) == pytest.approx(100.46)


def test_half_period_adds_180_degrees():
    assert mean_longitude(100.0, 365.0, 182.5) == pytest.approx(280.0)


# 1900 год - до эпохи J2000 (дни отрицательные), 2100 - после
@pytest.mark.parametrize("year", [1900, 2026, 2100])
def test_longitude_always_in_0_360(bodies, year):
    for position in get_positions(list(bodies.values()), f"{year}-06-15"):
        if position["longitude_deg"] is not None:  # у Солнца долготы нет
            assert 0 <= position["longitude_deg"] < 360


# ---------- координаты x = r * cos L, y = r * sin L ----------

def test_sun_is_in_center(bodies):
    position = object_position(bodies["Солнце"], 12345.0)
    assert (position["x_au"], position["y_au"]) == (0.0, 0.0)


def test_planets_stay_on_their_orbits(bodies):
    # орбиты круговые: расстояние до центра всегда равно большой полуоси
    for obj in bodies.values():
        if obj["object_type"] == "planet":
            position = object_position(obj, 5000.0)
            radius = math.hypot(position["x_au"], position["y_au"])
            assert radius == pytest.approx(obj["semi_major_axis_au"]), obj["name"]


# ---------- расстояние d = sqrt((x1 - x2)^2 + (y1 - y2)^2) ----------

def test_distance_formula():
    d = distance_between({"x_au": 1.0, "y_au": 0.0}, {"x_au": 0.0, "y_au": 1.0})
    assert d["au"] == pytest.approx(math.sqrt(2), abs=1e-4)
    assert d["km"] == round(math.sqrt(2) * AU_KM)


@pytest.mark.parametrize("date_str", ["1900-01-01", "2026-12-10", "2100-12-31"])
def test_sun_earth_distance_is_one_au(bodies, date_str):
    d = distance_on_date(bodies["Солнце"], bodies["Земля"], date_str)
    assert d["au"] == pytest.approx(1.0, abs=1e-4)
