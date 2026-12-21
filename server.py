import os
import secrets
import time

from flask import Flask, flash, render_template, redirect, request, session
from data import db_session
from data.categories import Category
from data.crosswords import Crosswords
from data.users import User
from data.words import Words
from forms.user import RegisterForm, LoginForm
from utils.add_points import add_points
from utils.api import APIError
from utils.get_points import get_points
from utils.get_user_id import get_user_id
from utils.start_session import start_session


def main():
    app = Flask(__name__)
    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY") or secrets.token_hex(32)

    db_session.global_init("db/crosswords.db")

    return app


app = main()


@app.route("/start")
def start():
    try:
        start_session(request.args.get("sessionId"))
    except APIError as exc:
        return str(exc), 502
    return redirect("/")


@app.route("/")
def index():
    session["cur_cross"] = 1
    session["guessed"] = list()
    session.pop("cross_started_at", None)
    session.pop("rewarded_crossword", None)
    if session.get("session_id") and session.get("user_id") is not None:
        try:
            get_points()
        except APIError as exc:
            app.logger.warning("Не удалось обновить очки: %s", exc)
    db_sess = db_session.create_session()
    cats = db_sess.query(Category)
    return render_template("index.html", cats=cats)


@app.route("/crosswords", methods=["POST", "GET"])
def chose_cross():
    session["guessed"] = []
    session.pop("cross_started_at", None)
    session.pop("rewarded_crossword", None)
    cat_id = request.form.get("cat")
    db_sess = db_session.create_session()
    crossds = db_sess.query(Crosswords).filter(Crosswords.id_category == cat_id)
    return render_template("chose_cross.html", crossds=crossds)


@app.route("/crosswords/<int:id>")
def crossword(id):
    if session.get("cur_cross") != id or session.get("cross_started_at") is None:
        session["cross_started_at"] = time.time()
        session.pop("rewarded_crossword", None)
        session["guessed"] = []
    session["cur_cross"] = id
    matrix = [[""] * 10 for i in range(10)]
    db_sess = db_session.create_session()
    words = db_sess.query(Words).filter(Words.id_cross == id)
    descr = list(map(lambda x: x.description, words))
    if db_sess.get(Crosswords, id) is None:
        return redirect("/")

    for ind, cross in enumerate(words):
        word = cross.word_iron.split()
        x, y = map(int, cross.coords.split())
        place = int(cross.place)
        f = False
        guessed = session.get("guessed")
        if word in guessed:
            f = True
        for i in range(len(word)):
            cell = word[i]
            if f:
                cell = cell.lower()
            if i == 0:
                matrix[y][x - 1] = (str(ind + 1), cross.id, "num")
            if i == place:
                matrix[y][x + i] = (cell, "bold_td")
            else:
                matrix[y][x + i] = (cell, "td")

    return render_template("crossword.html", cross=matrix, descr=descr)


@app.route("/add_word<int:id>")
def ans(id):
    db_sess = db_session.create_session()
    print(session.get("cur_cross"))
    ans = (
        db_sess.query(Words)
        .filter(Words.id_cross == int(session.get("cur_cross")), Words.id == id)
        .first()
    )
    return render_template("check.html", ans=ans)


@app.route(f"/check/<int:id>", methods=["POST", "GET"])
def check(id):
    cur_cross = session.get("cur_cross")
    res = request.form.get(str(id)).upper().replace("АЕ", "Æ")
    word = request.form.get("word").split()
    if res == "".join(word):
        guessed = session.get("guessed")
        guessed.append(word)
        session["guessed"] = guessed
    return redirect(f"/crosswords/{cur_cross}")


@app.route(f"/final_check", methods=["POST"])
def final_check():
    cur_cross = session.get("cur_cross")
    quest = request.form.get("quest", "").strip().upper()
    db_sess = db_session.create_session()
    cross = db_sess.get(Crosswords, cur_cross) if cur_cross else None
    if not cross:
        return redirect("/")
    if session.get("cross_started_at") is None:
        return redirect(f"/crosswords/{cur_cross}")

    if quest == cross.word_ans_rus.strip().upper():
        if (
            session.get("user_id") is not None
            and session.get("rewarded_crossword") != cur_cross
        ):
            started_at = session["cross_started_at"]
            elapsed = min(359999, max(0, int(time.time() - started_at)))
            hours, remainder = divmod(elapsed, 3600)
            minutes, seconds = divmod(remainder, 60)
            delta_time = f"{hours:02}:{minutes:02}:{seconds:02}"
            try:
                add_points(5, mission_id=cur_cross, delta_time=delta_time)
                session["rewarded_crossword"] = cur_cross
            except APIError as exc:
                app.logger.warning("Не удалось подтвердить начисление очков: %s", exc)
                flash("Кроссворд решён, но портал не подтвердил начисление очков.", "warning")

        return redirect("/victory")
    return redirect(f"/crosswords/{cur_cross}")


@app.route("/victory")
def victory():
    return render_template("victory.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    form = LoginForm()
    if form.validate_on_submit():
        try:
            get_user_id(form.login.data, form.password.data)
            return redirect("/")
        except APIError as exc:
            return render_template("login.html", message=str(exc), form=form)

    return render_template("login.html", title="Авторизация", form=form)


@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")


@app.route("/register", methods=["GET", "POST"])
def register():
    form = RegisterForm()
    if form.validate_on_submit():
        if form.password.data != form.password_again.data:
            return render_template(
                "register.html",
                title="Регистрация",
                form=form,
                message="Пароли не совпадают",
            )
        db_sess = db_session.create_session()
        if db_sess.query(User).filter(User.email == form.email.data).first():
            return render_template(
                "register.html",
                title="Регистрация",
                form=form,
                message="Такой пользователь уже есть",
            )
        user = User(name=form.name.data, email=form.email.data, about=form.about.data)
        user.set_password(form.password.data)
        db_sess.add(user)
        db_sess.commit()
        return redirect("/")
    return render_template("register.html", title="Регистрация", form=form)


if __name__ == "__main__":
    app.run()
