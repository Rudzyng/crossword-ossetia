from utils.api import request_json, save_player, session_path


def get_points() -> int:
    data = request_json("GET", session_path())
    save_player(data)
    return data.get("points", 0)
