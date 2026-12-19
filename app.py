import hmac
import os
import re
import secrets
import sqlite3
from contextlib import contextmanager
from functools import wraps
from pathlib import Path
from threading import Lock

from flask import Flask, abort, jsonify, redirect, request, send_from_directory, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash


BASE_DIR = Path(__file__).resolve().parent
PUBLIC_PAGES = {
    "about",
    "auth",
    "contact",
    "index",
    "prescription",
    "services",
    "shop",
}
PUBLIC_ROOT_ASSETS = {"auth.js", "cart.js", "lisa-logo.png", "stlye.css"}
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}

app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.environ.get("SECRET_KEY") or secrets.token_hex(32),
    DATABASE=os.environ.get("DATABASE_PATH", str(BASE_DIR / "instance" / "users.sqlite3")),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE", "").lower() in {"1", "true", "yes"},
    PERMANENT_SESSION_LIFETIME=60 * 60 * 24 * 7,
)
_database_lock = Lock()
_initialized_database = None


@contextmanager
def get_connection():
    connection = sqlite3.connect(app.config["DATABASE"])
    connection.row_factory = sqlite3.Row
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def init_database():
    database_path = Path(app.config["DATABASE"])
    database_path.parent.mkdir(parents=True, exist_ok=True)
    with get_connection() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )


@app.before_request
def ensure_database_initialized():
    global _initialized_database
    database_path = str(app.config["DATABASE"])
    if _initialized_database != database_path:
        with _database_lock:
            if _initialized_database != database_path:
                init_database()
                _initialized_database = database_path


def csrf_token():
    token = session.get("csrf_token")
    if token is None:
        token = secrets.token_urlsafe(32)
        session["csrf_token"] = token
    return token


def csrf_is_valid():
    submitted = request.headers.get("X-CSRF-Token", "")
    expected = session.get("csrf_token", "")
    return bool(submitted and expected and hmac.compare_digest(submitted, expected))


def require_csrf(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not csrf_is_valid():
            return jsonify(error="Your session expired. Refresh the page and try again."), 400
        return view(*args, **kwargs)

    return wrapped


def current_user():
    user_id = session.get("user_id")
    if user_id is None:
        return None

    with get_connection() as connection:
        return connection.execute(
            "SELECT id, name, email FROM users WHERE id = ?", (user_id,)
        ).fetchone()


def safe_next_path(value):
    allowed_paths = {"/", "/checkout.html"}
    allowed_paths.update("/" + page + ".html" for page in PUBLIC_PAGES if page != "auth")
    if not isinstance(value, str) or "\\" in value:
        return "/"
    path = value.split("?", 1)[0].split("#", 1)[0]
    return value if path in allowed_paths else "/"


@app.get("/")
def home():
    return send_from_directory(BASE_DIR, "index.html")


@app.get("/<page>.html")
def public_page(page):
    if page == "checkout":
        if current_user() is None:
            return redirect(url_for("public_page", page="auth", next="/checkout.html"))
        return send_from_directory(BASE_DIR, "checkout.html")
    if page not in PUBLIC_PAGES:
        abort(404)
    return send_from_directory(BASE_DIR, page + ".html")


@app.get("/<path:asset>")
def public_asset(asset):
    parts = Path(asset).parts
    if len(parts) == 1 and asset in PUBLIC_ROOT_ASSETS:
        return send_from_directory(BASE_DIR, asset)
    if len(parts) == 2 and parts[0].lower() == "imgaes":
        if Path(parts[1]).suffix.lower() in IMAGE_EXTENSIONS:
            return send_from_directory(BASE_DIR, asset)
    abort(404)


@app.get("/api/auth/csrf")
def get_csrf_token():
    return jsonify(csrfToken=csrf_token())


@app.get("/api/auth/me")
def get_current_user():
    user = current_user()
    if user is None:
        return jsonify(error="Not signed in."), 401
    return jsonify(user={"name": user["name"], "email": user["email"]})


@app.post("/api/auth/register")
@require_csrf
def register():
    data = request.get_json()
    if not isinstance(data, dict):
        return jsonify(error="Please submit a valid registration form."), 400

    name = data.get("name", "")
    email = data.get("email", "")
    password = data.get("password", "")

    if not isinstance(name, str) or not 2 <= len(name.strip()) <= 80:
        return jsonify(error="Enter your name (2 to 80 characters)."), 400
    name = name.strip()
    if not isinstance(email, str):
        return jsonify(error="Enter a valid email address."), 400
    email = email.strip().lower()
    if len(email) > 254 or re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email) is None:
        return jsonify(error="Enter a valid email address."), 400
    if not isinstance(password, str) or len(password) < 10:
        return jsonify(error="Your password must be at least 10 characters long."), 400
    if len(password) > 1024:
        return jsonify(error="Your password is too long."), 400

    try:
        with get_connection() as connection:
            cursor = connection.execute(
                "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                (name, email, generate_password_hash(password)),
            )
            user_id = cursor.lastrowid
    except sqlite3.IntegrityError:
        return jsonify(error="An account with this email already exists."), 409

    session.clear()
    session["user_id"] = user_id
    session["permanent"] = True
    csrf_token()
    return jsonify(redirect=safe_next_path(data.get("next")))


@app.post("/api/auth/login")
@require_csrf
def login():
    data = request.get_json()
    if not isinstance(data, dict):
        return jsonify(error="Please submit a valid sign-in form."), 400

    email = data.get("email", "")
    password = data.get("password", "")
    if not isinstance(email, str) or not isinstance(password, str):
        return jsonify(error="Email or password is incorrect."), 401
    email = email.strip().lower()

    with get_connection() as connection:
        user = connection.execute(
            "SELECT id, password_hash FROM users WHERE email = ?", (email,)
        ).fetchone()
    if user is None or not check_password_hash(user["password_hash"], password):
        return jsonify(error="Email or password is incorrect."), 401

    session.clear()
    session["user_id"] = user["id"]
    session["permanent"] = True
    csrf_token()
    return jsonify(redirect=safe_next_path(data.get("next")))


@app.post("/api/auth/logout")
@require_csrf
def logout():
    session.clear()
    return jsonify(success=True)


if __name__ == "__main__":
    app.run(host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", "5000")))
