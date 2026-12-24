"""حفظ الحسابات والنشرات: Postgres (مثل Neon) إذا فيه DATABASE_URL، وإلا ملف SQLite على الجهاز."""
import base64
import json
import sqlite3
import ssl
import threading
import time
from urllib.parse import unquote, urlsplit

TABLE = """CREATE TABLE IF NOT EXISTS baloot_users (
    id {pk}, name TEXT NOT NULL, name_key TEXT NOT NULL UNIQUE, pw_hash TEXT NOT NULL,
    overlay TEXT NOT NULL UNIQUE, version INTEGER NOT NULL, state TEXT NOT NULL)"""
FILES = "CREATE TABLE IF NOT EXISTS baloot_files (name TEXT PRIMARY KEY, body TEXT NOT NULL)"
COLS = "id, name, pw_hash, overlay, state"


class NameTaken(Exception):
    pass


class PgPool:
    """اتصالات Postgres قليلة يعاد استخدامها. القديم يُرمى، لأن Neon تقفل الاتصال وقت الفراغ."""
    MAX_IDLE, KEEP = 60, 4

    def __init__(self, url):
        import pg8000.dbapi
        self.connect = pg8000.dbapi.connect
        u = urlsplit(url)
        if u.scheme not in ("postgres", "postgresql") or not u.hostname:
            raise ValueError("DATABASE_URL must look like postgresql://user:password@host/dbname")
        self.args = dict(user=unquote(u.username or ""), password=unquote(u.password or ""), host=u.hostname,
                         port=u.port or 5432, database=unquote(u.path.lstrip("/")), timeout=15,
                         ssl_context=None if "sslmode=disable" in u.query else ssl.create_default_context())
        self.idle, self.lock = [], threading.Lock()

    def run(self, sql, args, fetch):
        conn = None
        with self.lock:
            while self.idle and conn is None:
                c, used = self.idle.pop()
                if time.monotonic() - used < self.MAX_IDLE:
                    conn = c
                else:
                    self._close(c)
        conn = conn or self.connect(**self.args)
        try:
            cur = conn.cursor()
            cur.execute(sql.replace("?", "%s"), args)
            out = cur.fetchone() if fetch else cur.rowcount
            conn.commit()
        except BaseException:
            self._close(conn)
            raise
        with self.lock:
            if len(self.idle) < self.KEEP:
                self.idle.append((conn, time.monotonic()))
                return out
        self._close(conn)
        return out

    @staticmethod
    def _close(conn):
        try:
            conn.close()
        except Exception:
            pass


class Store:
    error = Exception

    def __init__(self, url=None, path=None):
        self.pg = PgPool(url) if url else None
        if not url:
            self.db, self.lock = sqlite3.connect(path, check_same_thread=False), threading.Lock()
        self._run(TABLE.format(pk="BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY" if url
                               else "INTEGER PRIMARY KEY"))
        self._run(FILES)

    def _run(self, sql, args=(), fetch=False):
        """يرجع أول صف إذا fetch، وإلا عدد الصفوف اللي تغيرت."""
        if self.pg:
            return self.pg.run(sql, args, fetch)
        with self.lock, self.db:
            cur = self.db.execute(sql, args)
            return cur.fetchone() if fetch else cur.rowcount

    @staticmethod
    def _is_taken(e):
        info = e.args[0] if e.args else None
        return isinstance(e, sqlite3.IntegrityError) or (isinstance(info, dict) and info.get("C") == "23505")

    def _user(self, where, value):
        row = self._run(f"SELECT {COLS} FROM baloot_users WHERE {where} = ?", (value,), fetch=True)
        if row:
            return dict(zip(("id", "name", "pw_hash", "overlay"), row), state=json.loads(row[4]))

    def by_id(self, uid):
        return self._user("id", uid)

    def by_name(self, key):
        return self._user("name_key", key)

    def by_overlay(self, token):
        return self._user("overlay", token)

    def create(self, name, key, pw_hash, overlay, state):
        try:
            self._run("INSERT INTO baloot_users (name, name_key, pw_hash, overlay, version, state)"
                      " VALUES (?, ?, ?, ?, ?, ?)",
                      (name, key, pw_hash, overlay, state["version"], json.dumps(state, ensure_ascii=False)))
        except Exception as e:
            if self._is_taken(e):
                raise NameTaken from None
            raise
        return self.by_name(key)

    def save(self, uid, old_version, state):
        """يحفظ فقط إذا ما أحد غيّر النشرة من نسخة ثانية للسيرفر. يرجع False إذا تغيرت."""
        return self._run("UPDATE baloot_users SET version = ?, state = ? WHERE id = ? AND version = ?",
                         (state["version"], json.dumps(state, ensure_ascii=False), uid, old_version)) == 1

    def set_password(self, uid, pw_hash):
        self._run("UPDATE baloot_users SET pw_hash = ? WHERE id = ?", (pw_hash, uid))

    def delete(self, uid):
        self._run("DELETE FROM baloot_users WHERE id = ?", (uid,))

    def add_file(self, name, data):
        self._run("INSERT INTO baloot_files (name, body) VALUES (?, ?) ON CONFLICT (name) DO NOTHING",
                  (name, base64.b64encode(data).decode()))

    def get_file(self, name):
        row = self._run("SELECT body FROM baloot_files WHERE name = ?", (name,), fetch=True)
        return base64.b64decode(row[0]) if row else None
