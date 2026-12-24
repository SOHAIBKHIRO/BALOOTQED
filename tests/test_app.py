import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
from baloot import game, web


PW = "secret-pass-1"


@pytest.fixture
def make(tmp_path, monkeypatch):
    """Create the app on a temporary file, or on Postgres if TEST_DATABASE_URL is set (test database only)."""
    for k in ("DATABASE_URL", "RENDER", "SIGNUP_CODE", "BALOOT_SECRET"):
        monkeypatch.delenv(k, raising=False)
    url = os.environ.get("TEST_DATABASE_URL")
    if url:
        web.Store(url=url)._run("DROP TABLE IF EXISTS baloot_users")
        monkeypatch.setenv("DATABASE_URL", url)
    return lambda: web.create_app(tmp_path)


def signup(app, name="الحكم", code=200, **kw):
    c = app.test_client()
    r = c.post("/api/signup", json={"name": name, "password": PW, **kw})
    assert r.status_code == code, r.json
    return c


def login(app, name="الحكم", password=PW):
    c = app.test_client()
    return c, c.post("/api/login", json={"name": name, "password": password}).status_code


@pytest.fixture
def client(make):
    return signup(make())


def act(c, action, code=200, **kw):
    r = c.post("/api/action", json={"action": action, **kw})
    assert r.status_code == code, r.json
    return r.json


HOKM = {"type": "hokm", "suit": "spade", "team": 0}


def test_round_flow(client):
    assert act(client, "buy", buy=HOKM)["buy"] == HOKM
    s = act(client, "add", pts=[15, 22])
    assert s["totals"] == [15, 22] and s["buy"] is None and s["rounds"][0]["buy"] == HOKM
    s = act(client, "add", pts=[16, 0])
    assert s["totals"] == [31, 22]
    rid = s["rounds"][0]["id"]
    assert act(client, "edit", id=rid, pts=[10, 22], buy=None)["totals"] == [26, 22]
    assert act(client, "delete", id=rid)["totals"] == [16, 0]
    assert act(client, "undo")["totals"] == [26, 22]
    assert act(client, "undo")["totals"] == [31, 22]


def test_sakka(client):
    act(client, "finish", 400)
    assert act(client, "add", pts=[152, 152])["winner"] is None
    assert act(client, "add", pts=[0, 5])["winner"] == 1
    s = act(client, "finish")
    assert s["sakkat"] == [0, 1] and s["totals"] == [0, 0]
    assert s["can_undo"] is False
    act(client, "undo", 400)


def test_winner_when_play_continues(client):
    assert act(client, "add", pts=[151, 100])["winner"] is None
    assert act(client, "add", pts=[1, 0])["winner"] == 0        # 152 - 100
    assert act(client, "add", pts=[0, 51])["winner"] == 0       # 152 - 151
    assert act(client, "add", pts=[0, 1])["winner"] is None     # 152 - 152 is a tie
    assert act(client, "add", pts=[2, 9])["winner"] == 1        # both past the limit: higher score wins
    assert act(client, "add", pts=[20, 0])["winner"] == 0


def test_undo_only_touches_rounds(client):
    sun = {"type": "sun", "suit": None, "team": 1}
    assert act(client, "buy", buy=HOKM)["can_undo"] is False
    act(client, "add", pts=[5, 6])
    act(client, "buy", buy=sun)
    s = act(client, "rename", team=0, name="الحبايب")
    s = act(client, "edit", id=s["rounds"][0]["id"], pts=[7, 6], buy=HOKM)
    assert s["totals"] == [7, 6]
    assert act(client, "undo")["totals"] == [5, 6]
    s = act(client, "undo")
    assert s["rounds"] == [] and s["buy"] == sun and s["teams"][0] == "الحبايب"
    assert s["can_undo"] is False


def test_undo_keeps_buy(client):
    act(client, "buy", buy=HOKM)
    act(client, "add", pts=[5, 6])
    s = act(client, "undo")                      # wrong score: the bid comes back
    assert s["rounds"] == [] and s["buy"] == HOKM
    s = act(client, "add", pts=[6, 5])
    assert s["rounds"][0]["buy"] == HOKM and s["buy"] is None
    act(client, "edit", id=s["rounds"][0]["id"], pts=[9, 5], buy=HOKM)
    assert act(client, "undo")["buy"] is None    # undoing an edit does not restore a bid
    assert act(client, "undo", keep_buy=True)["buy"] is None


def test_undo_with_old_saved_steps(client):
    s = game.new_state()
    old = {"buy": None, "rounds": [], "sakkat": [0, 0]}
    s.update(buy=HOKM, undo=[old, dict(old, buy=HOKM)],
             rounds=[{"id": "a", "buy": None, "pts": [1, 2]}])
    s = game.apply(s, {"action": "undo"})
    assert s["rounds"] == [] and s["buy"] == HOKM


def test_new_sakka(client):
    act(client, "rename", team=0, name="الحبايب")
    act(client, "add", pts=[50, 6])
    s = act(client, "new")
    assert s["teams"] == ["الفريق الأول", "الفريق الثاني"]
    assert s["sakkat"] == [0, 0] and s["rounds"] == []
    act(client, "undo", 400)
    act(client, "add", pts=[160, 0])
    assert act(client, "new")["sakkat"] == [1, 0]
    act(client, "add", pts=[5, 0])
    s = act(client, "undo")                # undo stays within the new game
    assert s["totals"] == [0, 0] and s["sakkat"] == [1, 0] and not s["can_undo"]


def test_rename(client):
    act(client, "add", pts=[5, 6])
    s = act(client, "rename", team=1, name="  العميد ")
    assert s["teams"] == ["الفريق الأول", "العميد"] and s["totals"] == [5, 6]
    act(client, "rename", 400, team=0, name=" ")
    act(client, "rename", 400, team=2, name="x")


@pytest.mark.parametrize("bad", [
    {"action": "add", "pts": [0, 0]}, {"action": "add", "pts": [-1, 5]},
    {"action": "add", "pts": ["5", 1]}, {"action": "buy", "buy": {"type": "hokm", "team": 0}},
    {"action": "buy", "buy": {"type": "sun"}}, {"action": "nope"}, {"action": "undo"},
    {"action": "edit", "id": "x", "pts": [1, 1]},
])
def test_rejects(client, bad):
    assert client.post("/api/action", json=bad).status_code == 400


def test_retry_counts_once(client):
    act(client, "add", pts=[5, 0], rid="a")
    assert act(client, "add", pts=[5, 0], rid="a")["totals"] == [5, 0]


def test_accounts_are_separate(make):
    app = make()
    a, b = signup(app, "الحبايب"), signup(app, "Omar_1")
    act(a, "add", pts=[7, 9])
    act(b, "add", pts=[1, 2])
    act(b, "rename", team=0, name="العميد")
    assert a.get("/api/state").json["totals"] == [7, 9]
    assert a.get("/api/state").json["teams"][0] == "الفريق الأول"
    anon = app.test_client()
    ta, tb = (c.get("/api/me").json["overlay"] for c in (a, b))
    assert ta != tb
    assert anon.get("/api/overlay/" + ta).json["totals"] == [7, 9]
    assert anon.get("/api/overlay/" + tb).json["totals"] == [1, 2]
    assert anon.get("/o/" + ta).status_code == 200
    assert anon.get("/api/overlay/wrong").status_code == 404
    assert "الحبايب" not in anon.get("/api/overlay/" + ta).get_data(as_text=True)


def test_needs_login(make):
    app = make()
    signup(app)
    anon = app.test_client()
    assert anon.post("/api/action", json={"action": "reset"}).status_code == 401
    assert anon.get("/api/state").status_code == 401
    assert anon.get("/api/me").json == {"ok": False, "need_code": False}


def test_signup_rules(make, monkeypatch):
    app = make()
    signup(app, "Omar")
    signup(app, "omar", 409)
    signup(app, "ab", 400)
    signup(app, "<b>x</b>", 400)
    signup(app, "short pw", 400, password="1234567")
    monkeypatch.setenv("SIGNUP_CODE", "رمز-7")
    app = make()
    signup(app, "new one", 403)
    c = app.test_client()
    assert c.post("/api/signup", json={"name": "new one", "password": PW, "code": "رمز-7"}).status_code == 200


def test_login_limit(make):
    app = make()
    signup(app)
    assert login(app)[1] == 200
    assert [login(app, password="wrong-pass")[1] for _ in range(11)] == [401] * 10 + [429]
    assert login(app)[1] == 429


def test_change_password_signs_out_others(make):
    app = make()
    mine = signup(app)
    other, _ = login(app)
    assert mine.post("/api/password", json={"old": "nope", "new": "new-pass-22"}).status_code == 400
    assert mine.post("/api/password", json={"old": PW, "new": "new-pass-22"}).status_code == 200
    assert mine.get("/api/state").status_code == 200
    assert other.get("/api/state").status_code == 401
    assert login(app)[1] == 401 and login(app, password="new-pass-22")[1] == 200


def test_survives_restart(make):
    c = signup(make())
    act(c, "add", pts=[7, 9])
    token = c.get("/api/me").json["overlay"]
    again = make()
    assert login(again)[0].get("/api/state").json["totals"] == [7, 9]
    assert make().test_client().get("/api/overlay/" + token).json["totals"] == [7, 9]


def test_two_servers_do_not_lose_rounds(make):
    one, two = make(), make()
    a = signup(one)
    b, _ = login(two)
    act(b, "add", pts=[1, 0])
    act(a, "add", pts=[2, 0])
    assert act(b, "add", pts=[4, 0])["totals"] == [7, 0]


def test_db_failure_then_retry(make, monkeypatch):
    c = signup(make())
    real, calls = web.Store.save, []

    def flaky(self, *a):
        real(self, *a)                 # saved, but the connection dropped before the reply
        if not calls:
            calls.append(1)
            raise self.error("lost connection")
        return True
    monkeypatch.setattr(web.Store, "save", flaky)
    act(c, "add", 503, pts=[5, 0], rid="z")
    assert act(c, "add", pts=[5, 0], rid="z")["totals"] == [5, 0]


def test_hosted_needs_settings(make, monkeypatch):
    monkeypatch.setenv("RENDER", "true")
    with pytest.raises(SystemExit):
        make()


def guest(c, token=None, code=200, **action):
    r = c.post("/api/guest", json={"token": token, "action": action or None})
    assert r.status_code == code, r.json
    return r.json


def test_guest_plays_and_moves_to_new_account(make):
    app = make()
    c = app.test_client()
    g = guest(c)
    g = guest(c, g["token"], action="rename", team=0, name="النمور")
    first = guest(c, g["token"], action="add", pts=[5, 6], rid="a")
    assert first["state"]["totals"] == [5, 6] and "undo" not in first["state"]
    assert guest(c, g["token"], action="add", pts=[5, 6], rid="a")["state"]["totals"] == [5, 6]
    guest(c, first["token"], 400, action="add", pts=[0, 0])
    guest(c, first["token"][:-3] + "abc", 410)
    assert c.get("/api/me").json["ok"] is False
    mine = signup(app, token=first["token"])
    s = mine.get("/api/state").json
    assert s["totals"] == [5, 6] and s["teams"][0] == "النمور"
    assert act(mine, "undo")["totals"] == [0, 0]


def test_guest_login_never_overwrites_a_running_game(make):
    app = make()
    c = app.test_client()
    token = guest(c, guest(c)["token"], action="add", pts=[9, 9])["token"]
    mine = signup(app)
    body = {"name": "الحكم", "password": PW, "token": token}
    assert c.post("/api/login", json=body).json["moved"] is True
    assert mine.get("/api/state").json["totals"] == [9, 9]
    act(mine, "add", pts=[1, 0])
    assert c.post("/api/login", json=body).json["moved"] is False
    assert mine.get("/api/state").json["totals"] == [10, 9]


def test_guest_long_game_fits(make):
    c = make().test_client()
    g = guest(c)
    for i in range(80):
        g = guest(c, g["token"], action="add", pts=[i % 9 + 1, 0], rid=str(i))
    assert len(g["token"]) < 100_000


def test_fonts_come_from_the_database(make, tmp_path, monkeypatch):
    if os.environ.get("TEST_DATABASE_URL"):
        web.Store(url=os.environ["TEST_DATABASE_URL"])._run("DELETE FROM baloot_files")
    name, data = web.FONTS[0], bytes(range(256))
    folder = tmp_path / "font"
    folder.mkdir()
    monkeypatch.setattr(web, "FONT_DIR", folder)
    url = "/static/font/" + name
    r = make().test_client().get(url)
    assert r.status_code == 404 and r.headers["Cache-Control"] == "no-cache"
    (folder / name).write_bytes(data)
    make()
    (folder / name).unlink()
    c = make().test_client()
    r = c.get(url)
    assert r.data == data and r.mimetype == "font/woff2" and "max-age" in r.headers["Cache-Control"]
    assert c.get(url, headers={"If-None-Match": r.headers["ETag"]}).status_code == 304
    assert c.get("/static/font/other.woff2").status_code == 404


def test_tall_layout_has_its_own_place(client):
    base = {"teams": ["أ", "ب"], "limit": 152}
    s = act(client, "settings", **base, scale=80, top=40)
    assert (s["scale"], s["top"], s["tall"]) == (80, 40, game.DEFAULT_TALL)
    s = act(client, "settings", **base, layout="tall", scale=110, top=1500)
    assert (s["scale"], s["top"], s["tall"]) == (80, 40, {"scale": 110, "top": 1500})
    act(client, "settings", 400, **base, layout="tall", scale=150, top=10)
    act(client, "settings", 400, **base, scale=100, top=1500)


def test_accounts_saved_before_the_tall_layout():
    old = game.new_state()
    del old["tall"]
    assert game.public(old)["tall"] == game.DEFAULT_TALL
    new = game.apply(old, {"action": "settings", "teams": ["أ", "ب"], "limit": 152, "layout": "tall", "scale": 90, "top": 5})
    assert new["tall"] == {"scale": 90, "top": 5}
