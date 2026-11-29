import secrets
import hashlib
import hmac
import sqlite3

from database.db import get_connection, init_db
from database.repositories import create_user, get_user_by_login

ITERS = 600_000
ALGORITHM = "sha256"
LOGIN_MIN_LEN = 3
LOGIN_MAX_LEN = 20
PSWD_MIN_LEN = 8


class AuthError(Exception):
    pass


def hash_password(password):
    salt = secrets.token_bytes(16)
    hash_ = hashlib.pbkdf2_hmac(ALGORITHM, password.encode("utf-8"), salt, ITERS)
    salt_hex = salt.hex()
    hash_hex = hash_.hex()

    return f"{ALGORITHM}${ITERS}${salt_hex}${hash_hex}"


def verify_password(password, stored):
    alg, iters, salt_hex, hash_hex = stored.split("$")
    iters = int(iters)
    salt = bytes.fromhex(salt_hex)
    hash_ = bytes.fromhex(hash_hex)
    new_hash = hashlib.pbkdf2_hmac(alg, password.encode("utf-8"), salt, iters)

    return hmac.compare_digest(new_hash, hash_)


def register_user(conn, login, password):
    login = login.strip()
    if len(login) < LOGIN_MIN_LEN or len(login) > LOGIN_MAX_LEN:
        raise AuthError(f"Логин должен быть от {LOGIN_MIN_LEN} до {LOGIN_MAX_LEN} символов")
    if len(password) < PSWD_MIN_LEN:
        raise AuthError(f"Пароль не должен быть короче {PSWD_MIN_LEN} символов")
    password_hash = hash_password(password)
    try:
        user_id = create_user(conn, login, password_hash)
    except sqlite3.IntegrityError:
        raise AuthError("Логин уже занят")

    return user_id


def login_user(conn, login, password):
    login = login.strip()
    user = get_user_by_login(conn, login)
    if user is None or not verify_password(password, user["password_hash"]):
        raise AuthError("Неверный логин или пароль")

    return user["id"]


if __name__ == "__main__":
    print(hash_password("qwerty123"))
    store = hash_password("qwerty123")
    print(verify_password("qwerty123", store))
    print(verify_password("124", store))
    print(hmac.compare_digest(hash_password("qwerty123"), hash_password("qwerty123")))

    conn = get_connection(":memory:")
    init_db(conn)
    try:
        print(register_user(conn, login="admin", password="qwerty123"))
    except AuthError as e:
        print(e)

    try:
        register_user(conn, login="admin", password="342535487")
    except AuthError as e:
        print(e)

    try:
        print(register_user(conn, login="Admin", password="qwerty123"))
    except AuthError as e:
        print(e)

    try:
        register_user(conn, login="ad", password="1234556")
    except AuthError as e:
        print(e)

    try:
        register_user(conn, login="admisfdn", password="qwer")
    except AuthError as e:
        print(e)

    try:
        print(register_user(conn, login="  admmin  ", password="qwerty123"))
    except AuthError as e:
        print(e)

    try:
        print(login_user(conn, login="admin", password="qwerty123"))
    except AuthError as e:
        print(e)

    try:
        login_user(conn, login="ADMIN", password="qwerty123")
    except AuthError as e:
        print(e)

    try:
        login_user(conn, login="admin", password="qwerty122")
    except AuthError as e:
        print(e)

    try:
        login_user(conn, login="durak", password="qwerty123")
    except AuthError as e:
        print(e)

    try:
        print(login_user(conn, login="admmin", password="qwerty123"))
    except AuthError as e:
        print(e)
    conn.close()