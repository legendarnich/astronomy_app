"""Методы класса Api, которые отдают данные профиля фронтенду.

Здесь проверяется полоска опыта - именно в get_user_profile была ошибка
«уровень растёт, а полоска стоит на 0 / 100».

Api в каждом методе сам открывает соединение через get_connection().
У базы ":memory:" каждое новое соединение - новая пустая база, поэтому здесь
берём временный файл: все соединения смотрят в одну и ту же базу.
"""
import pytest

# main.py импортирует webview и bottle. Если их нет - эти тесты пропускаются, а не падают
pytest.importorskip("webview")
pytest.importorskip("bottle")

import main  # noqa: E402
from database.db import get_connection, init_db, seed_db  # noqa: E402


@pytest.fixture
def api(tmp_path, monkeypatch):
    # tmp_path - временная папка, которую pytest создаёт и удаляет сам
    db_file = tmp_path / "test.db"
    connection = get_connection(db_file)
    init_db(connection)
    seed_db(connection)
    connection.close()

    # monkeypatch подменяет get_connection внутри main.py только на время теста
    monkeypatch.setattr(main, "get_connection", lambda: get_connection(db_file))

    api = main.Api()
    assert api.register("tester", "password123")["status"] == "success"
    return api


def pass_topic(api, topic_id):
    assert api.start_test(topic_id)["status"] == "success"
    # в тесте подглядываем ключ ответов, чтобы ответить без ошибок
    answer_key = api._active_test["answer_key"]
    return api.submit_test({str(qid): index for qid, index in answer_key.items()})


def test_xp_bar_moves_after_test(api):
    profile = api.get_user_profile()
    assert (profile["level"], profile["current_xp"], profile["max_xp"]) == (1, 0, 50)
    assert (profile["progress_percent"], profile["xp_to_next_level"]) == (0.0, 50)

    pass_topic(api, 1)  # +100 XP, уровень 2 - это отрезок 50..150
    profile = api.get_user_profile()
    assert (profile["level"], profile["current_xp"], profile["max_xp"]) == (2, 50, 100)
    assert (profile["progress_percent"], profile["xp_to_next_level"]) == (50.0, 50)


def test_cards_collection(api):
    pass_topic(api, 1)
    cards = {card["id"]: card for card in api.get_user_cards_collection()["cards"]}
    assert cards[1]["collected"] is True
    assert cards[1]["card_summary"]          # у полученной карточки текст есть
    assert cards[2]["collected"] is False
    assert cards[2]["card_summary"] is None  # у закрытой - не отдаётся
