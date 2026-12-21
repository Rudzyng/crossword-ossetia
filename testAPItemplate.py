import os
import re
import socket
import subprocess
import sys
import time
import uuid
from urllib.parse import urlparse

from flask import Flask, jsonify, redirect, request

app = Flask(__name__)
app.json.ensure_ascii = False

GAME_URL = os.environ.get("GAME_URL", "http://127.0.0.1:5000").rstrip("/")

USERS = {
    "chert": {"password": "123", "UserId": 1, "Name": "Вася", "Points": 6},
    "test": {"password": "123", "UserId": 2, "Name": "Ломатель", "Points": 0},
}
DEFAULT_LOGIN = "chert"
SESSIONS = {}
RESULTS = []


def create_session(session_id: str, login: str | None = None) -> dict:
    if session_id not in SESSIONS:
        SESSIONS[session_id] = {"login": login}
        if login:
            u = USERS[login]
            print(f"[START] sessionId={session_id} -> {login} (UserId={u['UserId']}, Name='{u['Name']}')", flush=True)
        else:
            print(f"[START] sessionId={session_id} -> анонимный пользователь", flush=True)
    return SESSIONS[session_id]


def player(session_id: str):
    s = SESSIONS.get(session_id)
    if not s or not s["login"]:
        return None
    return USERS[s["login"]]


def public(u: dict) -> dict:
    return {"userId": u["UserId"], "name": u["Name"], "points": u["Points"]}


@app.get("/")
def index():
    return """
    <!doctype html>
    <html lang="ru">
    <head><meta charset="utf-8"><title>Тестовый портал</title></head>
    <body style="font-family: sans-serif; padding: 40px;">
        <form action="/launch" method="get" style="display: flex; gap: 16px; flex-wrap: wrap;">
            <button type="submit" name="mode" value="logged"
                    style="font-size: 20px; padding: 10px 24px; cursor: pointer;">Старт игры для залогиненного пользователя</button>
            <button type="submit" name="mode" value="anonymous"
                    style="font-size: 20px; padding: 10px 24px; cursor: pointer;">Старт игры для анонимного пользователя</button>
        </form>
    </body>
    </html>
    """


def game_is_running() -> bool:
    u = urlparse(GAME_URL)
    try:
        with socket.create_connection((u.hostname or "127.0.0.1", u.port or 80), timeout=0.5):
            return True
    except OSError:
        return False


def start_game() -> None:
    if game_is_running():
        return
    script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "server.py")
    print(f"[LAUNCH] запускаю игру: {script}", flush=True)
    subprocess.Popen([sys.executable, script], cwd=os.path.dirname(script))
    for _ in range(100):
        if game_is_running():
            return
        time.sleep(0.1)


@app.get("/launch")
def launch():
    start_game()
    if not game_is_running():
        return "Не удалось запустить server.py", 500

    mode = request.args.get("mode", "logged")
    session_id = uuid.uuid4().hex[:8]
    if mode == "anonymous":
        create_session(session_id)
    else:
        create_session(session_id, login=DEFAULT_LOGIN)
    url = f"{GAME_URL}/start?sessionId={session_id}"
    print(f"[LAUNCH] mode={mode} sessionId={session_id} -> {url}", flush=True)
    return redirect(url)


@app.route("/api/start", methods=["GET", "POST"])
def start():
    data = request.get_json(silent=True) or {}
    session_id = request.args.get("sessionId") or data.get("sessionId") or request.form.get("sessionId")
    if not session_id:
        return jsonify({"error": "нужен sessionId"}), 400
    create_session(session_id)
    u = player(session_id)
    return jsonify(public(u) if u else {})


@app.get("/api/sessions/<session_id>")
def get_session(session_id):
    u = player(session_id)
    if not u:
        return jsonify({})
    return jsonify(public(u))


@app.post("/api/sessions/<session_id>/points")
def add_points(session_id):
    u = player(session_id)
    if not u:
        return jsonify({"error": "session not found"}), 404

    data = request.get_json(silent=True) or {}
    points = data.get("points")
    if points is None:
        return jsonify({"error": "нужен points"}), 400
    mission_id = data.get("missionId", 0)
    delta_time = str(data.get("deltaTime") or "00:00:00")
    if not re.fullmatch(r"\d{2}:\d{2}:\d{2}", delta_time):
        return jsonify({"error": "deltaTime должен быть строкой HH:MM:SS"}), 400

    u["Points"] += points
    RESULTS.append({"sessionId": session_id, "login": SESSIONS[session_id]["login"],
                    "missionId": mission_id, "points": points, "deltaTime": delta_time})
    print(f"[POINTS] sessionId={session_id}: +{points} (missionId={mission_id}, deltaTime={delta_time}) -> Points={u['Points']}", flush=True)
    return jsonify({"result": "points saved", "Points": u["Points"]})


@app.post("/api/account/login")
def account_login():
    data = request.get_json(silent=True) or {}
    session_id = data.get("sessionId")
    if not session_id:
        return jsonify({"error": "нужен sessionId"}), 400

    create_session(session_id)
    login = data.get("login")
    user = USERS.get(login)
    if user and user["password"] == data.get("password"):
        SESSIONS[session_id]["login"] = login
        print(f"[LOGIN] ok: {login} -> sessionId={session_id} (UserId={user['UserId']}, Points={user['Points']})", flush=True)
        return jsonify({"sessionId": session_id, **public(user)})

    print(f"[LOGIN] fail: login={login!r} sessionId={session_id}", flush=True)
    return jsonify({})


@app.get("/api/results")
def results():
    return jsonify(RESULTS)


if __name__ == "__main__":
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "9001"))
    print(f"[PORTAL] тестовый портал: http://127.0.0.1:{port}/  (игра {GAME_URL} запускается кнопкой)", flush=True)
    app.run(host=host, port=port, debug=False)