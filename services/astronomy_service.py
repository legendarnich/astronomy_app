import math
from datetime import date, datetime
from typing import Any

J2000 = datetime(2000, 1, 1, 12, 0)  # эпоха t0, от неё отсчитываются L0 всех планет
MIN_YEAR = 1900
MAX_YEAR = 2100
AU_KM = 149_597_870.7  # 1 а.е. в километрах


class AstronomyError(Exception):
    """Неверные входные данные для модели (кривая дата, год вне диапазона)."""


def parse_date(value: str | date | datetime) -> datetime:
    """Приводит дату к datetime и проверяет, что год в пределах 1900-2100.
    С фронта проще всего присылать строку 'ГГГГ-ММ-ДД'."""
    if isinstance(value, datetime):
        dt = value
    elif isinstance(value, date):
        dt = datetime(value.year, value.month, value.day)
    else:
        try:
            dt = datetime.strptime(str(value).strip(), "%Y-%m-%d")
        except ValueError:
            raise AstronomyError("Дата должна быть в формате ГГГГ-ММ-ДД")
    if not MIN_YEAR <= dt.year <= MAX_YEAR:
        raise AstronomyError(f"Дата должна быть в диапазоне {MIN_YEAR}-{MAX_YEAR} гг.")
    return dt


def days_since_j2000(dt: datetime) -> float:
    """t - t0 в сутках. Для дат до 2000 года получится отрицательное число, и это нормально."""
    return (dt - J2000).total_seconds() / 86400


def mean_longitude(l0_deg: float, period_days: float, days: float) -> float:
    """L(t) = L0 + 360 * (t - t0) / T, приведённая к [0, 360).

    % в Python для отрицательных чисел возвращает положительный остаток
    (-30 % 360 == 330), так что прошлое считается без лишних проверок.
    """
    return (l0_deg + 360.0 * days / period_days) % 360.0


def object_position(obj: dict[str, Any], days: float) -> dict[str, Any]:
    """Координаты объекта в а.е., Солнце в начале координат."""
    if obj["object_type"] == "star":  # Солнце никуда не движется
        return {"id": obj["id"], "name": obj["name"],
                "longitude_deg": None, "x_au": 0.0, "y_au": 0.0}

    lon = mean_longitude(obj["mean_longitude_j2000_deg"], obj["orbital_period_days"], days)
    r = obj["semi_major_axis_au"]  # орбиты считаем круговыми, радиус = большая полуось
    rad = math.radians(lon)  # cos и sin работают с радианами
    return {
        "id": obj["id"],
        "name": obj["name"],
        "longitude_deg": round(lon, 4),
        "x_au": r * math.cos(rad),
        "y_au": r * math.sin(rad),
    }


def get_positions(objects: list[dict[str, Any]], when) -> list[dict[str, Any]]:
    """Координаты всех объектов на дату. objects - строки celestial_objects в виде dict."""
    days = days_since_j2000(parse_date(when))
    return [object_position(o, days) for o in objects]


def distance_between(p1: dict[str, Any], p2: dict[str, Any]) -> dict[str, float]:
    """d = sqrt((x1 - x2)^2 + (y1 - y2)^2), в а.е. и в км."""
    d_au = math.hypot(p1["x_au"] - p2["x_au"], p1["y_au"] - p2["y_au"])  # hypot берет корень из суммы квадратов
    return {"au": round(d_au, 4), "km": round(d_au * AU_KM)}


def distance_on_date(obj1: dict[str, Any], obj2: dict[str, Any], when) -> dict[str, float]:
    """Расстояние между двумя объектами на дату - для экрана «Сравнение»."""
    days = days_since_j2000(parse_date(when))
    return distance_between(object_position(obj1, days), object_position(obj2, days))