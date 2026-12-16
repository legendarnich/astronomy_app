"""Интеграционные тесты регистрации и авторизации (auth_service.py + таблица users).

Функции работают с настоящей схемой БД (в памяти): UNIQUE на логине,
запись и чтение хеша пароля проверяются вместе с кодом.
"""
import pytest

from database.repositories import get_user_by_login
from services.auth_service import AuthError, login_user, register_user, verify_password

LOGIN = "astro"
PASSWORD = "password123"


def count_users(conn):
    return conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]


def test_registration_stores_hash_not_password(conn):
    user_id = register_user(conn, LOGIN, PASSWORD)
    stored = get_user_by_login(conn, LOGIN)
    assert stored["id"] == user_id
    assert PASSWORD not in stored["password_hash"]          # пароль в открытом виде не хранится
    assert verify_password(PASSWORD, stored["password_hash"])

    # у одинаковых паролей разная соль, поэтому и хеши разные
    register_user(conn, "astro2", PASSWORD)
    assert get_user_by_login(conn, "astro2")["password_hash"] != stored["password_hash"]


def test_login_with_correct_password(conn):
    user_id = register_user(conn, LOGIN, PASSWORD)
    assert login_user(conn, LOGIN, PASSWORD) == user_id


@pytest.mark.parametrize("login, password", [
    (LOGIN, "wrongpass1"),     # неверный пароль
    ("nobody", PASSWORD),      # такого пользователя нет
])
def test_login_with_wrong_data_fails(conn, login, password):
    register_user(conn, LOGIN, PASSWORD)
    with pytest.raises(AuthError):
        login_user(conn, login, password)


def test_duplicate_login_is_rejected(conn):
    register_user(conn, LOGIN, PASSWORD)
    with pytest.raises(AuthError):  # сработало ограничение UNIQUE в таблице users
        register_user(conn, LOGIN, "otherpass1")
    assert count_users(conn) == 1


@pytest.mark.parametrize("login, password", [
    ("ab", PASSWORD),        # логин короче 3 символов
    ("a" * 21, PASSWORD),    # логин длиннее 20 символов
    (LOGIN, "1234567"),      # пароль короче 8 символов
])
def test_invalid_registration_data_is_rejected(conn, login, password):
    with pytest.raises(AuthError):
        register_user(conn, login, password)
    assert count_users(conn) == 0  # в базу ничего не записалось
