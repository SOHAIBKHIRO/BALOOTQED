"""Server start and admin commands."""
import getpass
import logging
import os
import secrets
import sys
import threading

from werkzeug.security import generate_password_hash

from . import game
from .store import Store
from .web import create_app, data_path, lan_ip, name_key, open_store


def reset_password(name):
    """python app.py reset-password <name>: set a new password for a locked-out user."""
    store = open_store(data_path())
    user = store.by_name(name_key(" ".join(name.split())))
    if not user:
        raise SystemExit("ما فيه حساب بهذا الاسم")
    new = secrets.token_urlsafe(9)
    store.set_password(user["id"], generate_password_hash(new))
    print(f"كلمة السر الجديدة لحساب {user['name']}: {new}")


def check_db():
    """python app.py check-db: test the database URL. The pasted value is hidden and never saved."""
    url = os.environ.get("DATABASE_URL") or getpass.getpass("Neon connection string (hidden): ")
    try:
        store = Store(url=url.strip())
        key = "check " + secrets.token_hex(6)
        user = store.create(key, key, "-", secrets.token_urlsafe(18), game.new_state())
        try:
            ok = store.save(user["id"], user["state"]["version"], {**user["state"], "version": 2})
            ok = ok and store.by_id(user["id"])["state"]["version"] == 2
        finally:
            store.delete(user["id"])
    except Exception as e:
        info = e.args[0] if e.args else e
        raise SystemExit(f"ما اشتغل: {type(e).__name__}: {info.get('M') if isinstance(info, dict) else info}")
    print("تمام، Neon تحفظ وتقرأ" if ok else "ما اشتغل: القراءة ما طابقت الحفظ")


def run_server():
    from waitress import serve

    logging.basicConfig(level=logging.INFO)
    app = create_app()
    host, port = os.environ.get("HOST", "0.0.0.0"), int(os.environ.get("PORT", 8090))
    if not os.environ.get("RENDER"):
        print(f"\n  This PC:             http://localhost:{port}")
        print(f"  Phone (same Wi-Fi):  http://{lan_ip()}:{port}\n", flush=True)
    if os.environ.get("OPEN_BROWSER") == "1":
        import webbrowser
        threading.Timer(1, webbrowser.open, [f"http://localhost:{port}"]).start()
    serve(app, host=host, port=port, threads=16)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    args = sys.argv[1:]
    if len(args) > 1 and args[0] == "reset-password":
        reset_password(" ".join(args[1:]))
    elif args == ["check-db"]:
        check_db()
    elif not args:
        run_server()
    else:
        raise SystemExit("الأوامر: python app.py [check-db | reset-password <الاسم>]")
