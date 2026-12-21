import os
from urllib.parse import quote
from uuid import uuid4

import requests
from flask import session


API_URL = os.environ.get("API_URL", "http://127.0.0.1:9001/api").rstrip("/")
TIMEOUT = 5


class APIError(Exception):
    pass


def request_json(method: str, path: str, **kwargs) -> dict:
    try:
        response = requests.request(
            method, f"{API_URL}{path}", timeout=TIMEOUT, **kwargs
        )
        response.raise_for_status()
    except requests.RequestException as exc:
        raise APIError("Не удалось выполнить запрос к порталу.") from exc

    try:
        data = response.json()
    except ValueError as exc:
        raise APIError("Портал вернул некорректный JSON.") from exc

    if not isinstance(data, dict):
        raise APIError("Портал вернул неожиданный формат ответа.")
    return data


def new_session_id() -> str:
    return uuid4().hex


def session_path() -> str:
    session_id = session.get("session_id")
    if not session_id:
        raise APIError("Не задан идентификатор сессии портала.")
    return f"/sessions/{quote(session_id, safe='')}"


def save_player(data: dict) -> None:
    if not data:
        for key in ("user_id", "user_name", "user_points"):
            session.pop(key, None)
        return

    if data.get("userId") is None:
        raise APIError("Портал не вернул идентификатор пользователя.")

    points = data.get("points")
    if not isinstance(points, int):
        raise APIError("Портал не вернул корректное количество очков.")
    session["user_id"] = data["userId"]
    session["user_name"] = data.get("name", "")
    session["user_points"] = points
