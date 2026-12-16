"""Выдача 5 особых достижений (check_achievements в game_service.py)."""
from database.repositories import get_user_achievement_codes

ALL_CODES = {"first_contact", "overmind", "flawless_victory", "lord_of_orbits", "per_aspera_ad_astra"}


def new_codes(result):
    """Коды достижений, полученных именно этой попыткой."""
    return {a["code"] for a in result["new_achievements"]}


# ---------- «Первый контакт» ----------

def test_first_contact_on_first_passed_test(take_test):
    assert new_codes(take_test(1, correct=3)) == set()  # провал - ничего
    assert "first_contact" in new_codes(take_test(1, correct=4))


def test_achievement_is_given_only_once(conn, user_id, take_test):
    take_test(1)
    assert new_codes(take_test(1)) == set()  # повторная сдача ничего не выдаёт
    rows = conn.execute(
        "SELECT COUNT(*) FROM user_achievements WHERE user_id = ?", (user_id,)
    ).fetchone()[0]
    assert rows == 2  # first_contact и flawless_victory, без дублей


# ---------- «Сверхразум»: 5 провалов подряд по одной теме ----------

def test_overmind_after_five_fails_in_a_row(take_test):
    for _ in range(4):
        assert "overmind" not in new_codes(take_test(1, correct=0))
    assert "overmind" in new_codes(take_test(1, correct=0))


def test_overmind_streak_resets_after_pass(take_test):
    for _ in range(4):
        take_test(1, correct=0)
    take_test(1)  # сдал - серия провалов прервана
    for _ in range(4):
        assert "overmind" not in new_codes(take_test(1, correct=0))
    assert "overmind" in new_codes(take_test(1, correct=0))  # снова 5 подряд


# ---------- «Без единой ошибки»: 5 из 5 с первой попытки ----------

def test_flawless_victory_on_first_attempt(take_test):
    assert "flawless_victory" in new_codes(take_test(1, correct=5))


def test_no_flawless_victory_if_not_first_attempt(take_test):
    take_test(1, correct=0)
    assert "flawless_victory" not in new_codes(take_test(1, correct=5))


# ---------- «Властелин орбит»: весь блок «Солнечная система» ----------

def test_lord_of_orbits_after_whole_first_block(take_test, topics_by_block):
    *first_four, last = topics_by_block[0]
    for topic_id in first_four:
        assert "lord_of_orbits" not in new_codes(take_test(topic_id))
    assert "lord_of_orbits" in new_codes(take_test(last))


# ---------- «Сквозь тернии к звёздам»: все темы + остальные 4 достижения ----------

def test_per_aspera_full_game(conn, user_id, take_test, all_topic_ids):
    first_topic = all_topic_ids[0]
    for _ in range(5):
        take_test(first_topic, correct=0)  # «Сверхразум»

    for topic_id in all_topic_ids:
        result = take_test(topic_id)
    # выдаётся сразу на последней теме
    assert "per_aspera_ad_astra" in new_codes(result)
    assert get_user_achievement_codes(conn, user_id) == ALL_CODES
