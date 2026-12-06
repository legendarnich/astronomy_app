from database.db import get_connection, init_db, seed_db
from services.game_service import start_test, finish_test, GameError
from services.auth_service import register_user, login_user, AuthError
import threading
import webview
from bottle import Bottle, static_file

app = Bottle()


@app.route('/')
def index():
    return static_file('index.html', root='./templates')


class Api:

    def __init__(self):
        # Приложение рассчитано на одного человека за компьютером, поэтому
        # данные текущей сессии храним прямо в полях объекта
        self._user_id = None      # None = никто не вошёл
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

    def menu_action(self, section_name):
        print(f"[МЕНЮ] Нажата кнопка: {section_name}")
        return {"status": "ok"}

    def open_topic(self, topic_name):
        print(f"[ПЕРЕХОД К ТЕМЕ] Открыта тема из справки: {topic_name}")
        return {"status": "ok"}

    def get_solar_system_data(self):
        """
        ЗАГЛУШКА ДАННЫХ ИЗ БД.
        Позже другой разработчик заменит этот словарь на SELECT-запрос к базе данных.
        L0 - средняя долгота на эпоху J2000 (градусы)
        T - сидерический период обращения (земные сутки)
        distance_au - большая полуось орбиты (а.е.)
        diameter_km - экваториальный диаметр (км)
        mass_kg - масса (кг)
        """
        return [
            {
                "id": "sun",
                "name": "Солнце",
                "is_star": True,
                "color": "#ffdf4d",
                "visual_radius": 18,
                "distance_au": 0.0,
                "L0": 0.0,
                "T": 1.0,
                "diameter_km": 1392700,
                "mass_kg": 1.9885e30,
                "period_text": "~230 млн лет (вокруг центра Галактики)",
                "features": "[Заглушка БД] Звезда класса G2V, источник энергии для всей системы.",
                "fact": "[Заглушка БД] На Солнце приходится 99,86% всей массы Солнечной системы.",
                "topic_name": "Звёзды и Солнце",
                "topic_unlocked": True,
                "unlock_hint": ""
            },
            {
                "id": "mercury",
                "name": "Меркурий",
                "is_star": False,
                "color": "#b5b5b5",
                "visual_radius": 4.2,
                "distance_au": 0.387,
                "L0": 252.25,
                "T": 87.969,
                "diameter_km": 4879,
                "mass_kg": 3.3011e23,
                "period_text": "88 земных суток",
                "features": "[Заглушка БД] Ближайшая к Солнцу планета с разреженной экзосферой.",
                "fact": "[Заглушка БД] Сутки на Меркурии длятся дольше его собственного года.",
                "topic_name": "Планеты земной группы",
                "topic_unlocked": True,
                "unlock_hint": ""
            },
            {
                "id": "venus",
                "name": "Венера",
                "is_star": False,
                "color": "#e6c280",
                "visual_radius": 5.8,
                "distance_au": 0.723,
                "L0": 181.98,
                "T": 224.701,
                "diameter_km": 12104,
                "mass_kg": 4.8675e24,
                "period_text": "224.7 земных суток",
                "features": "[Заглушка БД] Плотная углекислотная атмосфера и экстремальный парниковый эффект.",
                "fact": "[Заглушка БД] Вращается вокруг своей оси в обратную сторону по сравнению с Землёй.",
                "topic_name": "Планеты земной группы",
                "topic_unlocked": True,
                "unlock_hint": ""
            },
            {
                "id": "earth",
                "name": "Земля",
                "is_star": False,
                "color": "#4da6ff",
                "visual_radius": 6.2,
                "distance_au": 1.000,
                "L0": 100.46,
                "T": 365.256,
                "diameter_km": 12742,
                "mass_kg": 5.9722e24,
                "period_text": "365.25 суток",
                "features": "[Заглушка БД] Наличие жидкой воды на поверхности и защитного магнитного поля.",
                "fact": "[Заглушка БД] Единственная планета, название которой не связано с мифологией.",
                "topic_name": "Планеты земной группы",
                "topic_unlocked": True,
                "unlock_hint": ""
            },
            {
                "id": "mars",
                "name": "Марс",
                "is_star": False,
                "color": "#ff6b4a",
                "visual_radius": 4.8,
                "distance_au": 1.524,
                "L0": 355.45,
                "T": 686.980,
                "diameter_km": 6779,
                "mass_kg": 6.4171e23,
                "period_text": "687 земных суток",
                "features": "[Заглушка БД] Полярные ледяные шапки, следы древних рек и оксид железа в грунте.",
                "fact": "[Заглушка БД] На Марсе расположен вулкан Олимп высотой более 21 км.",
                "topic_name": "Планеты земной группы",
                "topic_unlocked": True,
                "unlock_hint": ""
            },
            {
                "id": "jupiter",
                "name": "Юпитер",
                "is_star": False,
                "color": "#d9a066",
                "visual_radius": 12.5,
                "distance_au": 5.203,
                "L0": 34.40,
                "T": 4332.59,
                "diameter_km": 139820,
                "mass_kg": 1.8982e27,
                "period_text": "11.86 земных лет",
                "features": "[Заглушка БД] Крупнейший газовый гигант с мощным магнитным полем и десятками спутников.",
                "fact": "[Заглушка БД] Большое Красное Пятно — гигантский шторм, бушующий столетиями.",
                "topic_name": "Планеты-гиганты",
                "topic_unlocked": False,
                "unlock_hint": "Пройдите тему «Планеты земной группы»"
            },
            {
                "id": "saturn",
                "name": "Сатурн",
                "is_star": False,
                "color": "#eed08c",
                "visual_radius": 10.5,
                "has_ring": True,
                "distance_au": 9.537,
                "L0": 49.94,
                "T": 10759.22,
                "diameter_km": 116460,
                "mass_kg": 5.6834e26,
                "period_text": "29.45 земных лет",
                "features": "[Заглушка БД] Газовый гигант с ярко выраженной системой ледяных колец.",
                "fact": "[Заглушка БД] Средняя плотность Сатурна меньше плотности воды.",
                "topic_name": "Планеты-гиганты",
                "topic_unlocked": False,
                "unlock_hint": "Пройдите тему «Планеты земной группы»"
            },
            {
                "id": "uranus",
                "name": "Уран",
                "is_star": False,
                "color": "#7de3f4",
                "visual_radius": 8.0,
                "distance_au": 19.191,
                "L0": 313.23,
                "T": 30688.5,
                "diameter_km": 50724,
                "mass_kg": 8.6810e25,
                "period_text": "84 земных года",
                "features": "[Заглушка БД] Ледяной гигант с метановой атмосферой голубоватого оттенка.",
                "fact": "[Заглушка БД] Вращается «лёжа на боку» — наклон оси составляет почти 98°.",
                "topic_name": "Планеты-гиганты",
                "topic_unlocked": False,
                "unlock_hint": "Пройдите тему «Планеты земной группы»"
            },
            {
                "id": "neptune",
                "name": "Нептун",
                "is_star": False,
                "color": "#4b70dd",
                "visual_radius": 7.8,
                "distance_au": 30.069,
                "L0": 304.88,
                "T": 60182.0,
                "diameter_km": 49244,
                "mass_kg": 1.0241e26,
                "period_text": "164.8 земных года",
                "features": "[Заглушка БД] Самая дальняя планета с сильнейшими ветрами в Солнечной системе.",
                "fact": "[Заглушка БД] Был открыт с помощью математических расчётов до наблюдения в телескоп.",
                "topic_name": "Планеты-гиганты",
                "topic_unlocked": False,
                "unlock_hint": "Пройдите тему «Планеты земной группы»"
            }
        ]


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

