"""Подсчёт XP и уровня (game_service.py + get_user_total_xp)."""
import pytest

from database.repositories import add_user_card, get_user_total_xp
from services.game_service import (
    MAX_LEVEL,
    MAX_XP,
    calculate_level,
    get_level_progress,
    get_xp_threshold_for_level,
)

# Пороги из ТЗ (таблица 3): на уровень n нужно 25 * n * (n - 1) XP
THRESHOLDS = {1: 0, 2: 50, 3: 150, 4: 300, 5: 500, 6: 750, 7: 1050, 8: 1400, 9: 1800, 10: 2250}


# parametrize запускает один и тот же тест для каждой пары (level, xp) - 10 тестов вместо 10 копий кода
@pytest.mark.parametrize("level, xp", THRESHOLDS.items())
def test_threshold_for_level(level, xp):
    assert get_xp_threshold_for_level(level) == xp


@pytest.mark.parametrize("level, xp", [(lvl, xp) for lvl, xp in THRESHOLDS.items() if lvl > 1])
def test_level_changes_exactly_on_threshold(level, xp):
    # ровно на пороге - уже новый уровень, на 1 XP меньше - ещё старый.
    # Здесь бы проявилась ошибка округления корня, если бы она была
    assert calculate_level(xp) == level
    assert calculate_level(xp - 1) == level - 1


def test_level_limits():
    assert calculate_level(0) == 1
    assert calculate_level(-50) == 1                  # отрицательный XP не роняет ниже 1
    assert calculate_level(MAX_XP * 10) == MAX_LEVEL  # и не поднимает выше 10
    assert get_xp_threshold_for_level(11) == MAX_XP


def test_progress_in_middle_of_level():
    progress = get_level_progress(200)  # уровень 3 занимает отрезок 150..300
    assert progress["level"] == 3
    assert progress["current_level_min_xp"] == 150
    assert progress["next_level_xp"] == 300
    assert progress["xp_to_next_level"] == 100
    # approx - сравнение дробных чисел с небольшой погрешностью
    assert progress["progress_percent"] == pytest.approx(33.3)


def test_all_topics_give_exactly_max_level(conn, user_id, all_topic_ids):
    # проверка баланса: 5 * 100 + 5 * 150 + 5 * 200 = 2250 - ровно 10 уровень
    assert get_user_total_xp(conn, user_id) == 0
    for topic_id in all_topic_ids:
        add_user_card(conn, user_id, topic_id)
    total = get_user_total_xp(conn, user_id)
    assert total == MAX_XP
    assert calculate_level(total) == MAX_LEVEL
