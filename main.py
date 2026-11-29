from database.db import get_connection, init_db
from services.auth_service import register_user, login_user, AuthError



class Api:
    def __init__(self):
        self._user_id = None
        self._login = None

    def register(self, login, password):
        conn = get_connection()
        try:
            self._user_id = register_user(conn, login, password)
            self._login = login.strip()
            return {"ok": True, "login": login}

        except AuthError as e:
            return {"ok": False, "error": str(e)}

        finally:
            conn.close()

    def login(self, login, password):
        conn = get_connection()
        try:
            self._user_id = login_user(conn, login, password)
            self._login = login.strip()
            return {"ok": True, "login": login}

        except AuthError as e:
            return {"ok": False, "error": str(e)}

        finally:
            conn.close()

    def logout(self):
        self._user_id = None
        self._login = None

        return {"ok": True}

    def get_current_user(self):
        if self._user_id is None:
            return {"ok": False, "error": "Не выполнен вход"}

        else:
            return {"ok": True, "login": self._login}


if __name__ == '__main__':
    conn = get_connection()
    init_db(conn)
    conn.close()

