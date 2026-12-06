from database.db import get_connection, init_db


def create_user(conn, login, password_hash): # Создание пользователя
    user = conn.execute("INSERT INTO users (login, password_hash) VALUES (?, ?)", (login, password_hash)).lastrowid
    conn.commit() # Сохранение изменений
    return user


def get_user_by_login(conn, login): # Чтение данных пользователя по логину
    user = conn.execute("SELECT id, login, password_hash FROM users WHERE login = ?", (login,)).fetchone()
    return user


def get_all_blocks(conn): # Получение данных блока
    rows = conn.execute(
        "SELECT id, name, order_num, xp_reward, rarity FROM blocks ORDER BY order_num"
    ).fetchall()
    return [dict(r) for r in rows]


def get_all_topics(conn): #Получение данных темы по блоку
    rows = conn.execute(
        "SELECT id, block_id, title, order_num FROM topics"
    ).fetchall()
    return [dict(r) for r in rows]


def get_topic_xp_reward(conn, topic_id): # Кол-во xp за тему
    """Сколько XP даёт тема = награда её блока."""

    row = conn.execute(
        "SELECT b.xp_reward FROM topics t JOIN blocks b ON b.id = t.block_id WHERE t.id = ?",
        (topic_id,),
    ).fetchone()
    return row["xp_reward"] if row else 0


def get_questions_by_topic(conn, topic_id): # Список вопросов по теме
    rows = conn.execute(
        "SELECT id, question_text, option_a, option_b, option_c, correct_option "
        "FROM questions WHERE topic_id = ?",
        (topic_id,),
    ).fetchall()
    return [dict(r) for r in rows]


# ---------- Прогресс пользователя ----------

def get_completed_topic_ids(conn, user_id): # Список id пройденных тем
    """Пройденные темы = темы, за которые есть карточка."""

    rows = conn.execute(
        "SELECT topic_id FROM user_cards WHERE user_id = ?", (user_id,)
    ).fetchall()
    return {r["topic_id"] for r in rows}


def get_user_total_xp(conn, user_id): # Вычисление общего кол-ва очков опыта пользователя
    """XP не хранится в БД, а вычисляется: сумма наград блоков по полученным карточкам."""

    row = conn.execute(
        "SELECT COALESCE(SUM(b.xp_reward), 0) AS xp "   
        "FROM user_cards uc "
        "JOIN topics t ON t.id = uc.topic_id "
        "JOIN blocks b ON b.id = t.block_id "
        "WHERE uc.user_id = ?",
        (user_id,),
    ).fetchone()
    return row["xp"]


def add_test_attempt(conn, user_id, topic_id, correct_count, total_count, is_passed):
    """Сохраняет любую попытку. Без commit внутри самой функции"""

    return conn.execute(
        "INSERT INTO test_attempts (user_id, topic_id, correct_count, total_count, is_passed) "
        "VALUES (?, ?, ?, ?, ?)",
        (user_id, topic_id, correct_count, total_count, int(is_passed)),
    ).lastrowid


def add_user_card(conn, user_id, topic_id):
    """Пытается выдать карточку. Возвращает True, если карточка новая."""

    cur = conn.execute(
        "INSERT OR IGNORE INTO user_cards (user_id, topic_id) VALUES (?, ?)",
        (user_id, topic_id),
    )
    return cur.rowcount == 1

# ---------- Достижения ----------

def get_all_achievements(conn):  # Справочник всех достижений
    rows = conn.execute(
        "SELECT id, code, title, description, icon_path FROM achievements"
    ).fetchall()
    return [dict(r) for r in rows]


def get_user_achievement_codes(conn, user_id):  # Множество кодов полученных достижений
    rows = conn.execute(
        "SELECT a.code FROM user_achievements ua "
        "JOIN achievements a ON a.id = ua.achievement_id "
        "WHERE ua.user_id = ?",
        (user_id,),
    ).fetchall()
    return {r["code"] for r in rows}


def get_topic_test_attempts(conn, user_id, topic_id):  # Попытки пользователя по теме (от старых к новым)
    rows = conn.execute(
        "SELECT id, correct_count, total_count, is_passed "
        "FROM test_attempts WHERE user_id = ? AND topic_id = ? ORDER BY id ASC",
        (user_id, topic_id),
    ).fetchall()
    return [
        {
            "id": r["id"],
            "correct_count": r["correct_count"],
            "total_count": r["total_count"],
            "is_passed": bool(r["is_passed"]),
        }
        for r in rows
    ]


def add_user_achievement(conn, user_id, achievement_id):
    """Пытается выдать достижение. Возвращает True, если достижение новое."""

    cur = conn.execute(
        "INSERT OR IGNORE INTO user_achievements (user_id, achievement_id) VALUES (?, ?)",
        (user_id, achievement_id),
    )
    return cur.rowcount == 1








if __name__ == '__main__':
    conn= get_connection(":memory:") # Установление соединения с БД в оперативной памяти
    init_db(conn) # Создание временных таблиц в оперативной памяти
    create_user(conn, login="admin", password_hash="text")
    print(dict(get_user_by_login(conn, login="admin")))
    print(get_user_by_login(conn, login="ne_admin"))
    create_user(conn, login="admin", password_hash="fail")
    conn.close() # Закрытие соединения
