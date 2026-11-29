import math
from typing import Any

MAX_LEVEL = 10
MAX_XP = 2250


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
    if index == 0:                  # стартовая тема всегда доступна
        return True, "Стартовая тема"

    prev_topic = sorted_topics[index - 1] # если предыдущая тема открыта, то и текущая открыта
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
    completed_set = set(completed_topic_ids) # убираем дубликаты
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

    result = [] # в этот список складываем карточки тем с их статусами
    for index, topic in enumerate(sorted_topics):
        is_completed = topic["id"] in completed_set # если id темы есть во множестве пройденных, запишется True
        unlocked, reason = _evaluate_topic_access(sorted_topics, index, completed_set) # распаковываем кортеж в две
        # переменные (с помощью запятой)
        lock_reason = "" if unlocked else reason

        topic_copy = dict(topic)  # создаем копию темы (словаря), чтобы не портить исходные данные
        topic_copy["is_completed"] = is_completed # создание новых ключей и значений к ним для удобства фронтенда
        topic_copy["is_unlocked"] = unlocked
        topic_copy["lock_reason"] = lock_reason
        result.append(topic_copy)

    return result

