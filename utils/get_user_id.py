from flask import session

from utils.api import APIError, new_session_id, request_json, save_player


def get_user_id(login: str, password: str) -> int:
    if not login or not password:
        raise APIError("Введите логин и пароль.")

    session_id = session.get("session_id") or new_session_id()
    data = request_json(
        "POST",
        "/account/login",
        json={"sessionId": session_id, "login": login, "password": password},
    )

    if data.get("userId") is None:
        raise APIError("Неверный логин или пароль.")

    new_session = data.get("sessionId")
    if not isinstance(new_session, str) or not new_session:
        raise APIError("Портал не вернул идентификатор сессии.")

    save_player(data)
    session["session_id"] = new_session
    return data["userId"]
