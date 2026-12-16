"""Генерация теста, проверка ответов и сохранение попыток."""
import random

import pytest

from database.repositories import (
    get_completed_topic_ids,
    get_questions_by_topic,
    get_topic_test_attempts,
    get_user_total_xp,
)
from services.game_service import (
    QUESTIONS_PER_TEST,
    GameError,
    check_answers,
    generate_test,
    start_test,
)


# ---------- generate_test: 5 случайных вопросов из 10 ----------

def test_test_has_five_different_questions(conn):
    public_test, answer_key = generate_test(get_questions_by_topic(conn, 1))
    ids = [q["question_id"] for q in public_test]
    assert len(ids) == QUESTIONS_PER_TEST
    assert len(set(ids)) == QUESTIONS_PER_TEST  # без повторов
    assert set(ids) == set(answer_key)          # ключ ответов ровно на эти вопросы


def test_answer_key_points_to_correct_option(conn):
    # после перемешивания индекс в ключе должен указывать на тот же правильный текст
    questions = {q["id"]: q for q in get_questions_by_topic(conn, 1)}
    public_test, answer_key = generate_test(list(questions.values()))
    for q in public_test:
        original = questions[q["question_id"]]
        right_text = original["option_" + original["correct_option"]]
        assert q["options"][answer_key[q["question_id"]]] == right_text


def test_correct_answer_is_not_sent_to_frontend(conn):
    public_test, _ = generate_test(get_questions_by_topic(conn, 1))
    for q in public_test:
        assert set(q) == {"question_id", "text", "options"}  # никаких correct_option
        assert len(q["options"]) == 3


def test_different_seeds_give_different_questions(conn):
    # random.Random(seed) - генератор с фиксированным зерном: с ним «случайность»
    # повторяема, а 20 разных зёрен должны дать больше одного набора вопросов
    questions = get_questions_by_topic(conn, 1)
    variants = {
        tuple(sorted(q["question_id"] for q in generate_test(questions, random.Random(seed))[0]))
        for seed in range(20)
    }
    assert len(variants) > 1


def test_options_are_shuffled(conn):
    # правильный ответ не должен всегда стоять на одном месте
    questions = get_questions_by_topic(conn, 1)
    positions = set()
    for seed in range(20):
        _, answer_key = generate_test(questions, random.Random(seed))
        positions.update(answer_key.values())
    assert positions == {0, 1, 2}


# ---------- check_answers: порог 4 из 5 ----------

ANSWER_KEY = {101: 0, 102: 1, 103: 2, 104: 0, 105: 1}


def answers_with(correct):
    """Ответы, где первые `correct` верные, а остальные - нет."""
    return {
        qid: right if i < correct else (right + 1) % 3
        for i, (qid, right) in enumerate(ANSWER_KEY.items())
    }


# Порог пишем числами из ТЗ, а не берём PASS_THRESHOLD из кода: иначе при
# случайной правке константы тест подстроился бы под ошибку вместо того, чтобы её поймать
@pytest.mark.parametrize("correct, passed", [
    (5, True),
    (4, True),   # 4 из 5 - ещё сдан
    (3, False),  # 3 из 5 - уже нет
    (0, False),
])
def test_pass_threshold(correct, passed):
    result = check_answers(ANSWER_KEY, answers_with(correct))
    assert result["correct_count"] == correct
    assert result["total_count"] == 5
    assert result["is_passed"] is passed


def test_string_keys_from_js_are_accepted():
    # из JS ключи объекта всегда приходят строками
    answers = {str(qid): str(right) for qid, right in ANSWER_KEY.items()}
    assert check_answers(ANSWER_KEY, answers)["correct_count"] == 5


# ---------- finish_test: попытки, карточка и XP ----------

def test_every_attempt_is_saved(conn, user_id, take_test):
    take_test(1, correct=2)
    take_test(1, correct=5)
    take_test(1, correct=5)
    attempts = get_topic_test_attempts(conn, user_id, 1)
    assert [a["is_passed"] for a in attempts] == [False, True, True]


def test_card_and_xp_only_on_first_pass(conn, user_id, take_test):
    first = take_test(1)
    assert first["card_awarded"] is True
    assert first["xp_gained"] == 100
    assert first["is_repeat_mode"] is False
    assert first["level_up"] is True  # 0 -> 100 XP: с 1 на 2 уровень

    repeat = take_test(1)
    assert repeat["card_awarded"] is False
    assert repeat["xp_gained"] == 0
    assert repeat["is_repeat_mode"] is True  # «Режим повторения»
    assert get_user_total_xp(conn, user_id) == 100  # повтор не нафармил опыт


def test_failed_test_gives_nothing(conn, user_id, take_test):
    result = take_test(1, correct=3)
    assert result["is_passed"] is False
    assert result["card_awarded"] is False
    assert result["xp_gained"] == 0
    assert result["is_repeat_mode"] is False
    assert get_completed_topic_ids(conn, user_id) == set()


def test_locked_topic_cannot_be_started(conn, user_id):
    with pytest.raises(GameError):  # тест проходит, только если ошибка действительно возникла
        start_test(conn, user_id, 2)  # тема 2 закрыта, пока не пройдена тема 1


def test_passing_topic_unlocks_next(conn, user_id, take_test):
    take_test(1)
    questions, _ = start_test(conn, user_id, 2)
    assert len(questions) == QUESTIONS_PER_TEST
