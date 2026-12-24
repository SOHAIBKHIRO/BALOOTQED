"""Web app: accounts, guest games, and the scoring and stream endpoints."""
import hashlib
import json
import logging
import os
import secrets
import socket
import threading
import time
import unicodedata
from pathlib import Path

from flask import Flask, Response, abort, jsonify, request, send_from_directory, session
from itsdangerous import BadData, URLSafeSerializer
from werkzeug.security import check_password_hash, generate_password_hash

from . import game
from .store import NameTaken, Store

ROOT = Path(__file__).resolve().parent.parent
FONT_DIR = Path(__file__).resolve().parent / "static" / "font"
FONTS = [f"thmanyahsans-{w}.woff2" for w in ("Regular", "Medium", "Bold", "Black")]
WINDOW = 300          # five minutes for counting failed attempts
log = logging.getLogger("baloot")


class Limiter:
    """Count attempts per key within a time window."""

    def __init__(self):
        self.hits, self.lock = {}, threading.Lock()

    def count(self, key, window=WINDOW):
        now = time.time()
        with self.lock:
            recent = [t for t in self.hits.get(key, []) if now - t < window]
            if recent:
                self.hits[key] = recent
            else:
                self.hits.pop(key, None)
            return len(recent)

    def add(self, key):
        with self.lock:
            if len(self.hits) > 5000:      # keep memory bounded
                self.hits = {k: v for k, v in self.hits.items() if time.time() - v[-1] < 3600}
            self.hits.setdefault(key, []).append(time.time())

    def clear(self, key):
        with self.lock:
            self.hits.pop(key, None)


def name_key(name):
    return unicodedata.normalize("NFKC", name).casefold()


def open_store(data):
    url = os.environ.get("DATABASE_URL")
    if url:
        return Store(url=url.strip())
    if os.environ.get("RENDER"):
        raise SystemExit("DATABASE_URL is missing: add the Neon connection string in Render > Environment")
    data.mkdir(parents=True, exist_ok=True)
    return Store(path=data / "accounts.db")


def secret_key(data):
    key = os.environ.get("BALOOT_SECRET")
    if key:
        return key
    if os.environ.get("RENDER"):
        raise SystemExit("BALOOT_SECRET is missing: add a long random value in Render > Environment")
    data.mkdir(parents=True, exist_ok=True)
    f = data / "config.json"
    cfg = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    if "secret" not in cfg:
        cfg["secret"] = secrets.token_hex(32)
        f.write_text(json.dumps(cfg), encoding="utf-8")
    return cfg["secret"]


def data_path(data_dir=None):
    return Path(data_dir or os.environ.get("BALOOT_DATA") or ROOT / "data")


def create_app(data_dir=None):
    data = data_path(data_dir)
    hosted = bool(os.environ.get("RENDER"))
    signup_code = os.environ.get("SIGNUP_CODE", "").strip()   # optional: only people with the code can sign up
    store = open_store(data)

    # Font files are not in the repository: local copies are saved to the database and served from there
    for name in FONTS:
        if (FONT_DIR / name).is_file():
            store.add_file(name, (FONT_DIR / name).read_bytes())
    fonts = {}

    users, tokens = {}, {}            # latest state of each account, so the overlay does not query the database twice a second
    locks, guard = {}, threading.Lock()
    limits = Limiter()
    hashing = threading.Semaphore(2)  # hashing uses a lot of memory, so limit how many run at once
    dummy = generate_password_hash(secrets.token_hex(8))

    app = Flask(__name__, static_folder="static")
    app.config.update(
        SECRET_KEY=secret_key(data),
        SESSION_COOKIE_SAMESITE="Lax", SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SECURE=hosted,
        PERMANENT_SESSION_LIFETIME=60 * 60 * 24 * 30,
        MAX_CONTENT_LENGTH=200_000,
    )

    signer = URLSafeSerializer(app.secret_key, salt="guest-game")

    def read_guest(b):
        try:
            return signer.loads(text(b, "token"))
        except BadData:
            return None

    def change(uid, fn):
        """Apply fn to the account's game and save it. Returns the new state, or None if it could not be saved."""
        with guard:
            lock = locks.setdefault(uid, threading.Lock())
        with lock:
            for _ in range(3):
                user = get_user(uid)
                old = user["state"]
                new = fn(old)
                try:
                    saved = new["version"] == old["version"] or store.save(uid, old["version"], new)
                except Exception:     # unknown whether it was saved: read from the database next time
                    users.pop(uid, None)
                    raise
                if saved:
                    user["state"] = new
                    remember(user)
                    return new
                users.pop(uid, None)  # another server instance saved first: reload and retry

    def remember(user):
        with guard:
            if len(users) > 500:
                users.clear()
                tokens.clear()
            users[user["id"]] = user
            tokens[user["overlay"]] = user["id"]
        return user

    def get_user(uid):
        user = users.get(uid)
        if user is None:
            user = store.by_id(uid)
            if user:
                remember(user)
        return user

    def stamp(user):                  # changes with the password, which signs out other devices
        return hashlib.sha256(user["pw_hash"].encode()).hexdigest()[:20]

    def current():
        uid = session.get("uid")
        user = get_user(uid) if uid else None
        return user if user and session.get("k") == stamp(user) else None

    def sign_in(user):
        session.clear()
        session.permanent = True
        session["uid"], session["k"] = user["id"], stamp(user)

    def body():
        b = request.get_json(silent=True)
        return b if isinstance(b, dict) else {}

    def text(b, key):
        v = b.get(key)
        return v if isinstance(v, str) else ""

    def fail(message, code):
        return jsonify(error=message), code

    def client_ip():
        return (hosted and request.headers.get("CF-Connecting-IP")) or request.remote_addr or "?"

    def state_reply(user):
        s = user["state"]
        if request.args.get("v") == str(s["version"]):
            return "", 204
        return jsonify(game.public(s))

    @app.after_request
    def headers(resp):
        if request.path.endswith(".woff2") and resp.status_code in (200, 304):
            resp.headers["Cache-Control"] = "public, max-age=604800"
        else:
            resp.headers["Cache-Control"] = "no-cache"
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["X-Frame-Options"] = "SAMEORIGIN"
        resp.headers["Referrer-Policy"] = "same-origin"
        return resp

    @app.errorhandler(store.error)
    def db_down(e):
        code = getattr(e, "code", None)
        if isinstance(code, int):     # ordinary HTTP errors such as 404
            return fail("غير موجود" if code == 404 else "طلب غير صحيح", code)
        log.exception("request failed")
        return fail("تعذر الحفظ الحين، حاول مرة ثانية", 503)

    @app.get("/")
    def index():
        return send_from_directory("static", "index.html")

    @app.get("/static/font/<name>")
    def font(name):
        if name not in FONTS:
            abort(404)
        if name not in fonts:
            data = store.get_file(name)
            if data is None:
                abort(404)
            fonts[name] = data
        resp = Response(fonts[name], mimetype="font/woff2")
        resp.add_etag()
        return resp.make_conditional(request)

    @app.get("/healthz")
    def health():
        return "ok"

    @app.get("/o/<token>")
    def overlay(token):
        return send_from_directory("static", "overlay.html")

    @app.get("/api/overlay/<token>")
    def overlay_state(token):
        uid = tokens.get(token)
        if uid is None:
            if limits.count(("token", client_ip())) >= 60:
                return fail("محاولات كثيرة", 429)
            user = store.by_overlay(token)
            if not user:
                limits.add(("token", client_ip()))
                return fail("الرابط غلط", 404)
            if user["id"] not in users:
                remember(user)
            tokens[token] = uid = user["id"]
        user = get_user(uid)
        return state_reply(user) if user else fail("الرابط غلط", 404)

    @app.get("/api/state")
    def state():
        user = current()
        return state_reply(user) if user else fail("سجّل الدخول أول", 401)

    @app.get("/api/me")
    def me():
        user = current()
        if not user:
            return jsonify(ok=False, need_code=bool(signup_code))
        return jsonify(ok=True, name=user["name"], overlay=user["overlay"], lan=None if hosted else lan_ip())

    @app.post("/api/signup")
    def signup():
        ip = client_ip()
        if limits.count(("signup", ip), 3600) >= 6 or limits.count("signup", 3600) >= 60:
            return fail("انفتحت حسابات كثيرة، حاول بعد ساعة", 429)
        b = body()
        if signup_code and not secrets.compare_digest(text(b, "code").strip().encode(), signup_code.encode()):
            limits.add(("signup", ip))
            return fail("رمز التسجيل غلط", 403)
        name, password = " ".join(text(b, "name").split()), text(b, "password")
        if not 3 <= len(name) <= 24 or not all(c.isalnum() or c in " _-." for c in name):
            return fail("اسم المستخدم من 3 إلى 24، حروف وأرقام بس", 400)
        if not 8 <= len(password) <= 128:
            return fail("كلمة المرور 8 خانات أو أكثر", 400)
        with hashing:
            pw = generate_password_hash(password)
        try:
            user = store.create(name, name_key(name), pw, secrets.token_urlsafe(18),
                                read_guest(b) or game.new_state())
        except NameTaken:
            return fail("اسم المستخدم مأخوذ، اختر غيره", 409)
        limits.add(("signup", ip))
        limits.add("signup")
        sign_in(remember(user))
        return jsonify(ok=True, moved=True)

    @app.post("/api/login")
    def login():
        b, ip = body(), client_ip()
        key, password = name_key(" ".join(text(b, "name").split()))[:60], text(b, "password")[:128]
        if limits.count(("ip", ip)) >= 25 or limits.count(("name", key)) >= 10:
            return fail("محاولات كثيرة، انتظر خمس دقائق", 429)
        user = store.by_name(key)
        with hashing:
            ok = check_password_hash(user["pw_hash"] if user else dummy, password)
        if not user or not ok:
            limits.add(("ip", ip))
            limits.add(("name", key))
            return fail("اسم المستخدم أو كلمة المرور غلط", 401)
        limits.clear(("name", key))
        cached = users.get(user["id"])
        if cached:                    # the cached state is the latest, so update only the password hash
            cached["pw_hash"] = user["pw_hash"]
            user = cached
        else:
            remember(user)
        g, moved = read_guest(b), False
        if g:
            before = user["state"]["version"]
            new = change(user["id"], lambda s: game.adopt(s, g))
            moved = bool(new) and new["version"] != before
        sign_in(user)
        return jsonify(ok=True, moved=moved)

    @app.post("/api/logout")
    def logout():
        session.clear()
        return jsonify(ok=True)

    @app.post("/api/password")
    def password():
        user = current()
        if not user:
            return fail("سجّل الدخول أول", 401)
        key = ("pw", user["id"])
        if limits.count(key) >= 10:
            return fail("محاولات كثيرة، انتظر خمس دقائق", 429)
        b = body()
        new = text(b, "new")
        if not 8 <= len(new) <= 128:
            return fail("كلمة المرور 8 خانات أو أكثر", 400)
        with hashing:
            if not check_password_hash(user["pw_hash"], text(b, "old")[:128]):
                limits.add(key)
                return fail("كلمة المرور الحالية غلط", 400)
            pw = generate_password_hash(new)
        store.set_password(user["id"], pw)
        user["pw_hash"] = pw
        sign_in(user)
        return jsonify(ok=True)

    @app.post("/api/action")
    def action():
        user = current()
        if not user:
            return fail("سجّل الدخول أول", 401)
        b = request.get_json(silent=True)
        if not isinstance(b, dict):
            return fail("طلب غير صحيح", 400)
        try:
            new = change(user["id"], lambda s: game.apply(s, b))
        except game.GameError as e:
            return fail(str(e), 400)
        return jsonify(game.public(new)) if new else fail("تعذر الحفظ الحين، حاول مرة ثانية", 503)

    @app.post("/api/guest")
    def guest():
        """Guest game: signed and kept in the browser. The server computes it and stores nothing."""
        b = body()
        s = read_guest(b) if b.get("token") else game.new_state()
        if s is None:
            return fail("النشرة المحفوظة في هذا المتصفح ما عادت صالحة", 410)
        if isinstance(b.get("action"), dict):
            try:
                s = game.apply(s, b["action"])
            except game.GameError as e:
                return fail(str(e), 400)
        return jsonify(state=game.public(s), token=signer.dumps(s))

    return app


def lan_ip():
    """This machine's address on the local network (sends no data)."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("192.0.2.1", 80))
            return s.getsockname()[0]
        except OSError:
            return "127.0.0.1"
