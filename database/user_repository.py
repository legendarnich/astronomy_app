from database.db import get_connection, init_db


def create_user(conn, login, password_hash): # Создвние пользователя
    get_connection() # Установка соединения с БД
    user = conn.execute("INSERT INTO users (login, password_hash) VALUES (?, ?)", (login, password_hash)).lastrowid # Получение id пользователя
    conn.commit() # Сохранение изменений
    return user


def get_user_by_login(conn, login): # Чтение данных пользователя по логину
    get_connection()
    user = conn.execute("SELECT id, login, password_hash FROM users WHERE login = ?", (login,)).fetchone() # Получени данных пользователя по логину
    return user


if __name__ == '__main__':
    conn = get_connection(":memory:") # Установление соединения с БД в оперативной памяти
    init_db(conn) # Создание временных таблиц в оперативной памяти
    create_user(conn, login="admin", password_hash="text")
    print(dict(get_user_by_login(conn, login="admin")))
    print(get_user_by_login(conn, login="ne_admin"))
    create_user(conn, login="admin", password_hash="fail")
    conn.close() # Закрытие соеднинения
