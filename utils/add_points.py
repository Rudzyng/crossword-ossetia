import re

from flask import session

from utils.api import APIError, request_json, session_path


def add_points(amount: int, mission_id: int = 0, delta_time: str = "00:00:00") -> int:
    if session.get("user_id") is None:
        raise APIError("Начисление очков доступно только авторизованным игрокам.")
    if not isinstance(amount, int) or amount <= 0:
        raise APIError("Количество начисляемых очков должно быть положительным целым числом.")
    if not re.fullmatch(r"\d{2}:[0-5]\d:[0-5]\d", delta_time):
        raise APIError("Время игры должно иметь формат HH:MM:SS.")

    data = request_json(
        "POST",
        f"{session_path()}/points",
        json={"points": amount, "missionId": mission_id, "deltaTime": delta_time},
    )

    points = data.get("Points", data.get("points"))
    if not isinstance(points, int):
        raise APIError("Портал не вернул корректное количество очков.")

    session["user_points"] = points
    return points
