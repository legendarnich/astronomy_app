from database.db import get_connection, init_db, seed_db
from services.game_service import (
    start_test, finish_test, is_topic_unlocked, get_level_progress,
    get_knowledge_tree_with_status, GameError,
)
from services.auth_service import register_user, login_user, AuthError
import threading
import webview
from bottle import Bottle, static_file
from database.repositories import (
    get_completed_topic_ids,
    get_all_blocks,
    get_all_topics,
    get_user_total_xp,
    get_all_achievements,
    get_user_achievement_codes,
    get_topic_by_id,
    get_topics_cards
)
import os
import sys

def get_resource_path(relative_path):
    """Возвращает корректный путь к ресурсам как при обычном запуске, так и из .exe."""
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(sys._MEIPASS, relative_path)
    return os.path.join(os.path.abspath("."), relative_path)

app = Bottle()

@app.route('/')
def index():
    return static_file('index.html', root=get_resource_path('templates'))


@app.route('/static/<filepath:path>')
def server_static(filepath):
    return static_file(filepath, root=get_resource_path('static'))


# Радиусы планет для отрисовки на Canvas (не настоящие размеры - тут выбраны
# "удобные для глаза" числа, иначе Меркурий был бы точкой на фоне Солнца).
VISUAL_RADII = {
    "Солнце": 18,
    "Меркурий": 4,
    "Венера": 6,
    "Земля": 6,
    "Марс": 5,
    "Юпитер": 13,
    "Сатурн": 11,
    "Уран": 8,
    "Нептун": 8,
}


class Api:

    def __init__(self):
        # Приложение рассчитано на одного человека за компьютером, поэтому
        # данные текущей сессии храним прямо в полях объекта
        self._user_id = None  # None = никто не вошёл
        self._login = None
        self._active_test = None  # сюда кладём ключ ответов, пока идёт тест

    def register(self, login, password):
        """Регистрация. После успеха пользователь сразу считается вошедшим."""
        conn = get_connection()
        try:
            self._user_id = register_user(conn, login, password)
            self._login = login.strip()
            return {"status": "success", "login": login}

        except AuthError as e:
            return {"status": "error", "message": str(e)}

        finally:
            conn.close()  # finally выполнится в любом случае: и после return, и после ошибки

    def login(self, login, password):
        """Вход по логину и паролю. Устроен так же, как register."""
        conn = get_connection()
        try:
            self._user_id = login_user(conn, login, password)
            self._login = login.strip()
            return {"status": "success", "login": login}

        except AuthError as e:
            return {"status": "error", "message": str(e)}

        finally:
            conn.close()

    def logout(self):
        """Выход: просто забываем всё о текущей сессии, включая незаконченный тест."""
        self._user_id = None
        self._login = None
        self._active_test = None
        return {"status": "success"}

    def get_current_user(self):
        if self._user_id is None:
            return {"status": "error", "message": "Не выполнен вход"}
        else:
            return {"status": "success", "login": self._login}

    def get_user_profile(self):
        """Возвращает логин, текущий уровень, опыт и список достижений пользователя."""
        if self._user_id is None:
            return {"status": "error", "message": "Не выполнен вход"}

        conn = get_connection()
        try:
            total_xp = get_user_total_xp(conn, self._user_id)
            # Уровень считаем той же функцией, что и finish_test, - иначе профиль
            # и экран результата теста показывают разные уровни
            progress = get_level_progress(total_xp)
            level = progress["level"]

            if progress["is_max_level"]:
                # на 10 уровне следующего порога нет - показываем полную полоску 2250 / 2250,
                # иначе на фронте вышло бы 0 / 0 и деление на ноль
                current_xp = max_xp = progress["total_xp"]
            else:
                # полоска показывает опыт внутри текущего уровня, а не общий
                current_xp = progress["total_xp"] - progress["current_level_min_xp"]
                max_xp = progress["next_level_xp"] - progress["current_level_min_xp"]

            all_achievements = get_all_achievements(conn)
            unlocked_codes = get_user_achievement_codes(conn, self._user_id)

            achievements_list = []
            for ach in all_achievements:
                achievements_list.append({
                    "code": ach["code"],
                    "title": ach["title"],
                    "description": ach["description"],
                    "icon_path": ach["icon_path"],
                    "unlocked": ach["code"] in unlocked_codes
                })

            return {
                "status": "success",
                "login": self._login,
                "level": level,
                "current_xp": current_xp,
                "max_xp": max_xp,
                "achievements": achievements_list
            }
        finally:
            conn.close()

    def get_user_cards_collection(self):
        """Возвращает все коллекционные карточки для альбома в профиле."""
        if self._user_id is None:
            return {"status": "error", "message": "Не выполнен вход"}

        conn = get_connection()
        try:
            blocks = get_all_blocks(conn)
            block_by_id = {b["id"]: b for b in blocks}

            # get_knowledge_tree_with_status сортирует темы по блокам и порядку
            tree = get_knowledge_tree_with_status(
                get_topics_cards(conn), blocks, get_completed_topic_ids(conn, self._user_id)
            )

            result = []
            for t in tree:
                block = block_by_id[t["block_id"]]
                collected = t["is_completed"]
                result.append({
                    "id": t["id"],
                    "title": t["title"],
                    "block_name": block["name"],
                    "rarity": block["rarity"],
                    # текст карточки - награда за тему, до прохождения его не отдаём
                    "card_summary": t["card_summary"] if collected else None,
                    "image_path": t["image_path"],
                    "collected": collected,
                })

            return {"status": "success", "cards": result}
        finally:
            conn.close()

    def get_topic_theory(self, topic_id):
        """Отдаёт текст и иллюстрацию темы для экрана «Теория». Проверяет, что
        тема открыта у текущего пользователя - закрытую тему прочитать нельзя
        даже прямым запросом"""

        if self._user_id is None:
            return {"status": "error", "message": "Не выполнен вход"}

        conn = get_connection()

        try:
            topic_id = int(topic_id)  # topic_id из JS может прийти строкой
            topic = get_topic_by_id(conn, topic_id)
            if topic is None:
                return {"status": "error", "message": "Тема не найдена"}

            unlocked, reason = is_topic_unlocked(
                topic_id,
                get_all_topics(conn),
                get_all_blocks(conn),
                get_completed_topic_ids(conn, self._user_id),
            )

            if not unlocked:
                return {"status": "error", "message": reason}

            return {
                "status": "success",
                "topic_id": topic["id"],
                "title": topic["title"],
                "text_content": topic["text_content"],
                "image_path": topic["image_path"],
            }

        finally:
            conn.close()

    def get_block_topics(self, block_id):
        """Возвращает список тем указанного блока со статусами доступности и прохождения."""
        if self._user_id is None:
            return {"status": "error", "message": "Не выполнен вход"}

        try:
            block_id = int(block_id)  # из JS может прийти строкой
        except (TypeError, ValueError):
            return {"status": "error", "message": "Некорректный раздел"}

        conn = get_connection()
        try:
            blocks = get_all_blocks(conn)
            target_block = next((b for b in blocks if b["id"] == block_id), None)
            if target_block is None:
                return {"status": "error", "message": "Раздел не найден"}

            tree = get_knowledge_tree_with_status(
                get_all_topics(conn), blocks, get_completed_topic_ids(conn, self._user_id)
            )

            result = [
                {
                    "id": t["id"],
                    "title": t["title"],
                    "order_num": t["order_num"],
                    "unlocked": t["is_unlocked"],
                    "completed": t["is_completed"],
                    "unlock_hint": t["lock_reason"],
                }
                for t in tree if t["block_id"] == block_id
            ]

            return {
                "status": "success",
                "block_name": target_block["name"],
                "topics": result
            }
        finally:
            conn.close()

    def start_test(self, topic_id):
        """Выдаёт фронту 5 вопросов по теме. Ключ ответов остаётся здесь."""
        if self._user_id is None:
            return {"status": "error", "message": "Не выполнен вход"}
        conn = get_connection()
        try:
            # topic_id из JS может прийти строкой, поэтому int()
            questions, answer_key = start_test(conn, self._user_id, int(topic_id))
            # Запоминаем, по какой теме тест и какие ответы верные - понадобится в submit_test
            self._active_test = {"topic_id": int(topic_id), "answer_key": answer_key}
            return {"status": "success", "questions": questions}  # ключ не отдаём
        except GameError as e:
            # Тема закрыта или в ней мало вопросов - текст ошибки показываем пользователю
            return {"status": "error", "message": str(e)}
        finally:
            conn.close()

    def submit_test(self, answers):
        """Принимает ответы {id вопроса: индекс варианта} и возвращает результат теста."""
        if self._user_id is None:
            return {"status": "error", "message": "Не выполнен вход"}
        if self._active_test is None:
            return {"status": "error", "message": "Нет активного теста"}

        test = self._active_test
        self._active_test = None  # тест одноразовый: повторно отправить те же ответы нельзя
        conn = get_connection()
        try:
            result = finish_test(conn, self._user_id, test["topic_id"], test["answer_key"], answers)
            # ** раскладывает словарь result в ответ: получится один плоский словарь со status
            return {"status": "success", **result}
        finally:
            conn.close()

    def get_solar_system_data(self):
        """Собирает данные обо всех объектах Солнечной системы из БД для 2D-модели."""
        if self._user_id is None:
            return {"status": "error", "message": "Не выполнен вход"}

        conn = get_connection()
        try:
            topics = get_all_topics(conn)
            blocks = get_all_blocks(conn)
            completed_topic_ids = get_completed_topic_ids(conn, self._user_id)

            # Присоединяем тему к объекту, чтобы знать её название и порядок
            # для проверки доступа; сортировка - чтобы фронт не возился с порядком сам
            query = """
                SELECT 
                    c.*,
                    t.title AS topic_name,
                    t.order_num AS topic_order,
                    t.block_id AS block_id
                FROM celestial_objects c
                JOIN topics t ON c.topic_id = t.id
                ORDER BY c.semi_major_axis_au ASC
            """
            rows = conn.execute(query).fetchall()
            result = []

            for row in rows:
                is_star = row["object_type"] == "star"
                period_days = row["orbital_period_days"]

                # Формируем человекочитаемый текст периода обращения
                if is_star:
                    period_text = "~230 млн лет (вокруг центра Галактики)"
                elif period_days < 400:
                    period_text = f"{round(period_days, 1)} земных суток"
                else:
                    period_text = f"{round(period_days / 365.25, 2)} земных лет"

                # is_topic_unlocked всегда возвращает причину (даже когда открыто,
                # например "Стартовая тема"), а фронт ждёт в unlock_hint пустую
                # строку в этом случае - подсказка нужна только когда закрыто.
                unlocked, reason = is_topic_unlocked(row["topic_id"], topics, blocks, completed_topic_ids)
                hint = "" if unlocked else reason

                result.append({
                    "id": row["id"],
                    "name": row["name"],
                    "is_star": is_star,
                    "color": row["color"],
                    "visual_radius": VISUAL_RADII.get(row["name"], 6),
                    "has_ring": row["name"] == "Сатурн",
                    "distance_au": row["semi_major_axis_au"],
                    "L0": row["mean_longitude_j2000_deg"],
                    "T": 1.0 if period_days is None else period_days,
                    "diameter_km": row["diameter_km"],
                    "mass_kg": row["mass_kg"],
                    "period_text": period_text,
                    "features": row["features"],
                    "fact": row["fact"],
                    "topic_id": row["topic_id"],
                    "topic_name": row["topic_name"],
                    "topic_unlocked": unlocked,
                    "unlock_hint": hint,
                })

            return result
        finally:
            conn.close()


def start_server():
    app.run(host='127.0.0.1', port=8080, quiet=True)


if __name__ == '__main__':
    conn = get_connection()
    try:
        init_db(conn)
        seed_db(conn)
    finally:
        conn.close()

    server_thread = threading.Thread(target=start_server, daemon=True)
    server_thread.start()

    api = Api()

    webview.create_window(
        title='Astronomy_app',
        url='http://127.0.0.1:8080',
        js_api=api,
        width=1180,
        height=760,
        resizable=True,
        background_color='#050510'
    )
    webview.start()
