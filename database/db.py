import sys
import sqlite3
from pathlib import Path

from database.seed_data import (
    BLOCKS_DATA, TOPICS_DATA,
    ACHIEVEMENTS_DATA,
    QUESTIONS_DATA,
    CELESTIAL_OBJECTS_DATA
)

if getattr(sys, 'frozen', False):
    # В собранном .exe: базу сохраняем рядом с Astronomy_app.exe,
    # а schema.sql берём из вшитых ресурсов (sys._MEIPASS)
    DB_PATH = Path(sys.executable).parent / "astronomy.db"
    SCHEMA_PATH = Path(sys._MEIPASS) / "database" / "schema.sql"
else:
    # При обычном запуске через Python оставляем всё как было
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


def seed_db(conn):
    count = conn.execute("SELECT COUNT(*) FROM blocks").fetchone()[0]
    if count > 0:
        return

    with conn:
        conn.executemany(
            "INSERT INTO blocks (id, name, order_num, xp_reward, rarity) " 
            "VALUES (:id, :name, :order_num, :xp_reward, :rarity)",
            BLOCKS_DATA
        )

        conn.executemany(
            "INSERT INTO topics (id, block_id, title, text_content, card_summary, image_path, order_num) " 
            "VALUES (:id, :block_id, :title, :text_content, :card_summary, :image_path, :order_num)",
            TOPICS_DATA
        )

        conn.executemany(
            "INSERT INTO achievements (code, title, description, icon_path) " 
            "VALUES (:code, :title, :description, :icon_path)",
            ACHIEVEMENTS_DATA
        )

        conn.executemany(
            "INSERT INTO questions (topic_id, question_text, option_a, option_b, option_c, correct_option) " 
            "VALUES (:topic_id, :question_text, :option_a, :option_b, :option_c, :correct_option)",
            QUESTIONS_DATA

        )

        conn.executemany(

            "INSERT INTO celestial_objects "

            "(topic_id, name, object_type, color, diameter_km, mass_kg, "

            "semi_major_axis_au, orbital_period_days, mean_longitude_j2000_deg, features, fact) "

            "VALUES (:topic_id, :name, :object_type, :color, :diameter_km, :mass_kg, "

            ":semi_major_axis_au, :orbital_period_days, :mean_longitude_j2000_deg, :features, :fact)",

            CELESTIAL_OBJECTS_DATA

        )


if __name__ == "__main__":
    conn = get_connection()
    init_db(conn)
    seed_db(conn)
    print(conn.execute("SELECT COUNT(*) FROM blocks").fetchone()[0])
    print(conn.execute("SELECT COUNT(*) FROM topics").fetchone()[0])
    print(conn.execute("SELECT COUNT(*) FROM achievements").fetchone()[0])
    print(conn.execute("SELECT COUNT(*) FROM questions").fetchone()[0])
    seed_db(conn)
    print(conn.execute("SELECT COUNT(*) FROM blocks").fetchone()[0])
    conn.close()

