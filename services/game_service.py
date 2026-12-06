import math
import random
from typing import Any

from database.repositories import (
    get_all_blocks,
    get_all_topics,
    get_questions_by_topic,
    get_completed_topic_ids,
    get_topic_xp_reward,
    get_user_total_xp,
    add_test_attempt,
    add_user_card,
    get_all_achievements,
    get_user_achievement_codes,
    get_topic_test_attempts,
    add_user_achievement,
)

MAX_LEVEL = 10
MAX_XP = 2250

QUESTIONS_PER_TEST = 5
PASS_THRESHOLD = 4  # минимум верных ответов для прохождения


# 1. Расчёт порога XP для уровня
# Эта функция нужна, чтобы знать, сколько всего опыта нужно для конкретного уровня
def get_xp_threshold_for_level(level: int) -> int:
    if level <= 1:
        return 0  # для 1-го уровня опыт не нужен, порог равен 0
    if level > MAX_LEVEL:
        level = MAX_LEVEL  # защита от выхода за пределы: если передать 11-й уровень,
        # функция вернёт порог для 10-го (2250)
    return 25 * level * (level - 1)  # формула суммы арифметической прогрессии


# 2. Расчёт текущего уровня
# Обратная задача: у нас есть набранный опыт игрока (total_xp), нужно узнать его уровень.
def calculate_level(total_xp: int) -> int:
    if total_xp <= 0:  # если опыта нет (или по ошибке пришло отрицательное число),
        return 1  # игрок остаётся на 1-м уровне
    if total_xp >= MAX_XP:  # если набрано 2250 XP или больше, сразу возвращаем 10-й уровень.
        return MAX_LEVEL

    level = math.floor((1 + math.sqrt(1 + 0.16 * total_xp)) / 2)  # квадратное уравнение, решешённое относительно n
    return min(MAX_LEVEL, max(1, level))  # гарантируем нахождение уровня в пределах [1,10]


# 3. Сводка прогресса для профиля """
def get_level_progress(total_xp: int) -> dict[str, Any]:
    safe_xp = max(0, total_xp)  # страховка от отрицательных значений
    current_level = calculate_level(safe_xp)  # узнаем текущий уровень игрока
    is_max_level = current_level >= MAX_LEVEL  # страховка от значения уровня больше максимального
    current_level_min_xp = get_xp_threshold_for_level(current_level)  # узнаем мин. кол-во опыта для перехода на уровень
    if is_max_level:  # Задаём параметры прогресса, когда пользователь дошел до макс. уровня
        next_level_xp = MAX_XP
        xp_to_next_level = 0
        progress_percent = 100.0
    else:
        next_level_xp = get_xp_threshold_for_level(
            current_level + 1)  # сколько всего очков суммарно нужно для след. уровня
        xp_to_next_level = max(0, next_level_xp - safe_xp)  # сколько очков осталось заработать до след. уронвя
        level_span = next_level_xp - current_level_min_xp  # сколько очков в одном уровне
        xp_in_current_level = safe_xp - current_level_min_xp  # сколько очков было заработано именно на текущем уровне
        progress_percent = round((xp_in_current_level / level_span) * 100, 1)  # сколько процентов от уровня пройденно
    return {
        "level": current_level,  # собираем все показатели в один словарь и возвращаем в бэкенд
        "total_xp": safe_xp,
        "current_level_min_xp": current_level_min_xp,
        "next_level_xp": next_level_xp,
        "xp_to_next_level": xp_to_next_level,
        "progress_percent": progress_percent,
        "is_max_level": is_max_level,
    }


def _sort_topics(
        topics: list[dict[str, Any]],
        blocks: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """ Внутренняя функция: выстраивает все темы в сквозную очередь по блокам
    """
    block_order_map = {b["id"]: b["order_num"] for b in blocks}  # перебираем циклом ключи и их значения, и кладём в b
    # сортируем все темы по порядку: sorted (что сортируем, по какому правилу сортируем)
    return sorted(
        topics,
        key=lambda t: (block_order_map.get(t["block_id"], 999), t["order_num"]),
        # объявили анонимную ф-ю, передали в неё словарь : (Порядковый номер блока, порядковый номер темы)
        # Метод словаря: .get(key, default) ищет в словаре ключ t["block_id"]. Если ключ найден — возвращает его
        # значение (порядковый номер блока). Если ключа нет — не выбрасывает ошибку KeyError,
        # а безопасно возвращает запасное значение 999.

        # Двухуровневое сравнение кортежей: Python сравнивает два кортежа (a1, b1) и (a2, b2) так: сначала
        # сравнивает первые элементы (a1 и a2 — номера блоков),
        # и только если они равны — переходит ко вторым (b1 и b2 — номера тем).
    )


def _evaluate_topic_access(
        sorted_topics: list[dict[str, Any]],
        index: int,
        completed_set: set[int],
) -> tuple[bool, str]:
    """ Внутренняя функция: определяет доступность темы по её позиции в очереди.
    """
    topic = sorted_topics[index]
    if topic["id"] in completed_set:
        return True, "Тема уже пройдена"
    if index == 0:  # стартовая тема всегда доступна
        return True, "Стартовая тема"

    prev_topic = sorted_topics[index - 1]  # если предыдущая тема открыта, то и текущая открыта
    if prev_topic["id"] in completed_set:
        return True, "Тема открыта"
    return False, f"Сначала пройдите тему «{prev_topic['title']}»"


# 4. Проверка доступности темы
def is_topic_unlocked(
        topic_id: int,
        topics: list[dict[str, Any]],
        blocks: list[dict[str, Any]],
        completed_topic_ids: set[int] | list[int],  # аргумент либо множество целых чисел, либо список целых чисел
) -> tuple[bool, str]:  # кортеж нужен для хранения неделимого ответа функции: тема открыта/закрыта, так она называется)
    """ Проверяет, доступна ли тема для изучения по правилам прогрессии (ФТ-3).
        Возвращает кортеж: (is_unlocked, reason).
    """
    completed_set = set(completed_topic_ids)  # убираем дубликаты
    sorted_topics = _sort_topics(topics, blocks)
    for index, topic in enumerate(sorted_topics):
        if topic["id"] == topic_id:  # открываем запрашиваемую пользователем тему
            return _evaluate_topic_access(sorted_topics, index, completed_set)
    return False, "Тема не найдена"


# 5. Проверка доступности всех тем для отображения на экране "Дерево знаний"
def get_knowledge_tree_with_status(
        topics: list[dict[str, Any]],
        blocks: list[dict[str, Any]],
        completed_topic_ids: set[int] | list[int],
) -> list[dict[str, Any]]:
    """Формирует список всех тем с флагами статуса для экрана «Дерево знаний».
    """
    completed_set = set(completed_topic_ids)
    sorted_topics = _sort_topics(topics, blocks)

    result = []  # в этот список складываем карточки тем с их статусами
    for index, topic in enumerate(sorted_topics):
        is_completed = topic["id"] in completed_set  # если id темы есть во множестве пройденных, запишется True
        unlocked, reason = _evaluate_topic_access(sorted_topics, index, completed_set)  # распаковываем кортеж в две
        # переменные (с помощью запятой)
        lock_reason = "" if unlocked else reason

        topic_copy = dict(topic)  # создаем копию темы (словаря), чтобы не портить исходные данные
        topic_copy["is_completed"] = is_completed  # создание новых ключей и значений к ним для удобства фронтенда
        topic_copy["is_unlocked"] = unlocked
        topic_copy["lock_reason"] = lock_reason
        result.append(topic_copy)

    return result


class GameError(Exception):
    """Ошибка игровой логики: тема закрыта, в теме мало вопросов и т.п."""


# 6. Генерация теста
def generate_test(
        questions: list[dict[str, Any]],
        rng: random.Random | None = None,
) -> tuple[list[dict[str, Any]], dict[int, int]]:
    """Собирает тест из вопросов темы: 5 случайных вопросов, варианты в каждом перемешаны.

    Возвращает:
      public_test - вопросы для показа на экране, правильных ответов там нет;
      answer_key  - {id вопроса: индекс правильного варианта после перемешивания}.
    Ключ остаётся в Python и во фронтенд не уходит, иначе ответы можно подсмотреть.
    Свой rng (например, random.Random(42)) можно передать в тестах, чтобы результат был предсказуемым.
    """
    rng = rng or random.Random()
    if len(questions) < QUESTIONS_PER_TEST:
        raise GameError("В теме недостаточно вопросов для теста")

    chosen = rng.sample(questions, QUESTIONS_PER_TEST)  # sample берёт без повторов

    public_test = []
    answer_key = {}
    for q in chosen:
        # Букву держим рядом с текстом: после перемешивания по ней найдём правильный вариант
        options = [("a", q["option_a"]), ("b", q["option_b"]), ("c", q["option_c"])]
        rng.shuffle(options)

        # next() берёт первый подходящий элемент, а правильный вариант всегда ровно один
        correct_index = next(
            i for i, (letter, _) in enumerate(options) if letter == q["correct_option"]
        )

        public_test.append({
            "question_id": q["id"],
            "text": q["question_text"],
            "options": [text for _, text in options],  # буквы не отдаём, только тексты
        })
        answer_key[q["id"]] = correct_index

    return public_test, answer_key


# 7. Проверка ответов
def check_answers(
        answer_key: dict[int, int],
        user_answers: dict[Any, int],
) -> dict[str, Any]:
    """Сверяет ответы пользователя с ключом.
    user_answers приходит с фронта в виде {id вопроса: индекс выбранного варианта}."""

    # Из JS ключи объекта всегда приходят строками ("12", а не 12), поэтому приводим к int
    normalized = {}
    for k, v in (user_answers or {}).items():
        try:
            normalized[int(k)] = int(v)
        except (TypeError, ValueError):
            continue  # что-то непонятное просто пропускаем, это будет считаться ошибкой

    details = []
    correct_count = 0
    # Идём по ключу, а не по ответам: так пропущенный вопрос тоже попадёт в подсчёт
    for question_id, correct_index in answer_key.items():
        is_correct = normalized.get(question_id) == correct_index  # нет ответа -> None -> False
        correct_count += is_correct  # True прибавляется как 1, False как 0
        details.append({"question_id": question_id, "is_correct": is_correct})

    total = len(answer_key)
    return {
        "correct_count": correct_count,
        "total_count": total,
        "is_passed": correct_count >= PASS_THRESHOLD,
        "details": details,
    }


# 8. Старт теста
def start_test(conn, user_id: int, topic_id: int):
    """Проверяет, что тема открыта пользователю, и генерирует для неё тест."""
    unlocked, reason = is_topic_unlocked(
        topic_id,
        get_all_topics(conn),
        get_all_blocks(conn),
        get_completed_topic_ids(conn, user_id),
    )
    if not unlocked:
        # Интерфейс и так не пустит в закрытую тему, но проверяем ещё и здесь, на всякий случай
        raise GameError(reason)

    return generate_test(get_questions_by_topic(conn, topic_id))


# 9. Завершение теста
def finish_test(conn, user_id: int, topic_id: int,
                answer_key: dict[int, int], user_answers: dict) -> dict[str, Any]:
    """Проверяет ответы, сохраняет попытку и при первом успехе выдаёт карточку и XP."""
    result = check_answers(answer_key, user_answers)
    xp_before = get_user_total_xp(conn, user_id)  # запоминаем, чтобы потом понять, был ли новый уровень

    # with conn - это транзакция: либо сохранятся и попытка, и карточка, либо ничего.
    # При выходе из блока будет commit, а если вылетит исключение - rollback
    with conn:
        add_test_attempt(conn, user_id, topic_id,
                         result["correct_count"], result["total_count"], result["is_passed"])
        card_awarded = False
        if result["is_passed"]:
            card_awarded = add_user_card(conn, user_id, topic_id)  # True только при первом прохождении

    # XP отдельно нигде не хранится, он считается по карточкам. Поэтому нет новой карточки - нет и XP
    xp_gained = get_topic_xp_reward(conn, topic_id) if card_awarded else 0

    new_achievements = check_achievements(conn, user_id, topic_id)

    progress = get_level_progress(xp_before + xp_gained)
    return {
        **result,  # распаковываем результат проверки: correct_count, is_passed и т.д.
        # Режим повторения: тест сдан, но карточка уже была, поэтому XP не начисляем
        "is_repeat_mode": result["is_passed"] and not card_awarded,
        "card_awarded": card_awarded,
        "xp_gained": xp_gained,
        "level_up": progress["level"] > calculate_level(xp_before),
        "progress": progress,
        "new_achievements": new_achievements,
    }


    # 10. Проверка достижений
def check_achievements(conn, user_id: int, topic_id: int) -> list[dict[str, Any]]:
    """Проверяет условия всех 5 особых достижений после попытки теста,
    выдаёт новые в рамках транзакции и возвращает список только что полученных."""
    achievements_by_code = {a["code"]: a for a in get_all_achievements(conn)}
    unlocked_codes = get_user_achievement_codes(conn, user_id)

    topic_attempts = get_topic_test_attempts(conn, user_id, topic_id)
    if not topic_attempts:
        return []

    last_attempt = topic_attempts[-1]
    newly_unlocked: list[dict[str, Any]] = []

    def award(code: str) -> None:
        if code in unlocked_codes or code not in achievements_by_code:
            return
        ach = achievements_by_code[code]
        if add_user_achievement(conn, user_id, ach["id"]):
            unlocked_codes.add(code)
            newly_unlocked.append(ach)

    with conn:
        # 1) «Первый контакт» — успешно пройти первый тест
        if "first_contact" not in unlocked_codes and last_attempt["is_passed"]:
            award("first_contact")

        # 2) «Сверхразум» — 5 раз подряд провалить тест по одной и той же теме
        if "overmind" not in unlocked_codes and len(topic_attempts) >= 5:
            if all(not a["is_passed"] for a in topic_attempts[-5:]):
                award("overmind")

        # 3) «Без единой ошибки» — пройти тест по любой теме на 5 из 5 с первой попытки
        if (
                "flawless_victory" not in unlocked_codes
                and len(topic_attempts) == 1
                and last_attempt["is_passed"]
                and last_attempt["correct_count"] == last_attempt["total_count"]):
                award("flawless_victory")

        # 4) «Властелин орбит» — собрать все карточки блока «Солнечная система»
        if "lord_of_orbits" not in unlocked_codes and last_attempt["is_passed"]:
            solar_block = next(
                (b for b in get_all_blocks(conn) if b["name"] == "Солнечная система"),
                None,
            )
            if solar_block:
                completed_ids = get_completed_topic_ids(conn, user_id)
                solar_topic_ids = {
                    t["id"] for t in get_all_topics(conn) if t["block_id"] == solar_block["id"]
                }
                if solar_topic_ids and solar_topic_ids.issubset(completed_ids):
                    award("lord_of_orbits")

        # 5) «Сквозь тернии к звёздам» — пройти все темы и получить остальные 4 достижения
        if "per_aspera_ad_astra" not in unlocked_codes:
            other_four = {"first_contact", "overmind", "flawless_victory", "lord_of_orbits"}
            if other_four.issubset(unlocked_codes):
                all_topic_ids = {t["id"] for t in get_all_topics(conn)}
                completed_ids = get_completed_topic_ids(conn, user_id)
                if all_topic_ids and all_topic_ids.issubset(completed_ids):
                    award("per_aspera_ad_astra")

    return newly_unlocked
