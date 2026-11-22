import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / "astronomy.db"
SCHEMA_PATH = Path(__file__).parent / "schema.sql"


def get_connection(db_path=DB_PATH): # Установление соединения с БД
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON") # Включения проверки внешних ключей
    conn.row_factory = sqlite3.Row # Формат чтения
    return conn


def init_db(conn): # Создание таблиц
    conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
    conn.commit()


if __name__ == "__main__":
    conn = get_connection()
    init_db(conn)
    conn.close()
