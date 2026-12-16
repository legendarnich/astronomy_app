"""Общие фикстуры для всех тестов.

Фикстура - функция, которую pytest вызывает сам перед тестом. Тест просто
указывает её имя в аргументах и получает
результат. Так у каждого теста своя свежая база, и тесты не влияют друг на друга.
"""
import pytest

from database.db import get_connection, init_db, seed_db
from database.repositories import create_user, get_all_blocks, get_all_topics
from services.game_service import finish_test, start_test


@pytest.fixture
def conn():
    """База в памяти с полной схемой и всеми данными из seed_data.py."""
    # ":memory:" - база живёт только в оперативной памяти и исчезает после теста,
    # настоящий astronomy.db тесты не трогают
    connection = get_connection(":memory:")
    init_db(connection)
    seed_db(connection)
    yield connection  # код после yield выполнится, когда тест закончится
    connection.close()


@pytest.fixture
def user_id(conn):
    """Новый игрок без прогресса. Хэш пароля не важен - вход здесь не проверяем."""
    return create_user(conn, "tester", "hash")


@pytest.fixture
def topics_by_block(conn):
    """id тем по блокам в порядке прохождения: [[1..5], [6..10], [11..15]]."""
    topics = sorted(get_all_topics(conn), key=lambda t: t["order_num"])
    return [
        [t["id"] for t in topics if t["block_id"] == block["id"]]
        for block in get_all_blocks(conn)  # блоки уже отсортированы по order_num
    ]


@pytest.fixture
def all_topic_ids(topics_by_block):
    """Все темы игры подряд - в том порядке, в котором они открываются."""
    return [topic_id for block in topics_by_block for topic_id in block]


@pytest.fixture
def take_test(conn, user_id):
    """Возвращает функцию «пройти тест по теме с N верными ответами».

    В тестах можно писать take_test(1, correct=3) вместо start_test,
    ключа ответов и finish_test каждый раз.
    """
    def _take_test(topic_id, correct=5):
        _, answer_key = start_test(conn, user_id, topic_id)
        answers = {}
        for i, (question_id, right_index) in enumerate(answer_key.items()):
            # первые `correct` вопросов - верно, остальные - соседний, заведомо неверный вариант
            answers[question_id] = right_index if i < correct else (right_index + 1) % 3
        return finish_test(conn, user_id, topic_id, answer_key, answers)

    return _take_test
