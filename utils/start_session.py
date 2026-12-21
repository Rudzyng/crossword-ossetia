from flask import session

from utils.api import new_session_id, request_json, save_player


def start_session(session_id: str | None = None) -> dict:
    session_id = session_id or new_session_id()
    data = request_json("GET", "/start", params={"sessionId": session_id})
    save_player(data)
    session["session_id"] = session_id
    return data
