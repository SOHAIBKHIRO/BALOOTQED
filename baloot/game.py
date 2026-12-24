"""Scoring rules: bids ("buy"), rounds, totals, games ("sakka") and undo."""
import copy
import uuid

TYPES = ("sun", "hokm", "ashkal")
SUITS = ("spade", "heart", "diamond", "club")
UNDO_LIMIT = 60
DEFAULT_TEAMS = ("الفريق الأول", "الفريق الثاني")
DEFAULT_TALL = {"scale": 100, "top": 220}   # vertical screens: below TikTok's top bar


class GameError(ValueError):
    """An error whose text is shown to the user."""


def new_state():
    return {
        "version": 1,
        "teams": list(DEFAULT_TEAMS),
        "limit": 152,
        "show_sakkat": False,
        "scale": 100,
        "top": 24,
        "tall": dict(DEFAULT_TALL),
        "buy": None,
        "rounds": [],
        "sakkat": [0, 0],
        "undo": [],
        "seen": [],
    }


def totals(state):
    return [sum(r["pts"][i] for r in state["rounds"]) for i in (0, 1)]


def winner(state):
    a, b = totals(state)
    if a == b or max(a, b) < state["limit"]:
        return None
    return 0 if a > b else 1


def public(state):
    out = {k: v for k, v in state.items() if k not in ("undo", "seen")}
    out.setdefault("tall", dict(DEFAULT_TALL))     # accounts saved before the vertical layout existed
    out.update(totals=totals(state), winner=winner(state), can_undo=bool(state["undo"]))
    return out


def _int(value, low, high, label):
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise GameError(f"{label}: اكتب رقماً من {low} إلى {high}")
    return value


def _buy(data):
    if data is None:
        return None
    if not isinstance(data, dict) or data.get("type") not in TYPES:
        raise GameError("اختر نوع المشترى")
    if type(data.get("team")) is not int or data["team"] not in (0, 1):
        raise GameError("اختر الفريق المشتري")
    suit = data.get("suit") if data["type"] == "hokm" else None
    if data["type"] == "hokm" and suit not in SUITS:
        raise GameError("اختر شكل الحكم")
    return {"type": data["type"], "suit": suit, "team": data["team"]}


def _pts(data):
    if not isinstance(data, list) or len(data) != 2:
        raise GameError("اكتب نقاط الفريقين")
    return [_int(p, 0, 999, "النقاط") for p in data]


def _round(state, rid):
    for r in state["rounds"]:
        if r["id"] == rid:
            return r
    raise GameError("هذي الجولة ما عادت موجودة")


def _name(value):
    name = " ".join(str(value or "").split())
    if not 1 <= len(name) <= 30:
        raise GameError("اسم الفريق من حرف إلى 30 حرفاً")
    return name


def _settings(state, d):
    names = d.get("teams")
    if not isinstance(names, list) or len(names) != 2:
        raise GameError("اكتب اسم الفريقين")
    names = [_name(n) for n in names]
    limit = _int(d.get("limit"), 1, 999, "نهاية الصكة")
    tall = d.get("layout") == "tall"
    scale = _int(d.get("scale"), 50, 115 if tall else 180, "حجم الشريط")
    top = _int(d.get("top"), 0, 1700 if tall else 1000, "بعد الشريط عن الأعلى")
    state.update(teams=names, limit=limit, show_sakkat=bool(d.get("show_sakkat")))
    state.update({"tall": {"scale": scale, "top": top}} if tall else {"scale": scale, "top": top})


def adopt(state, guest):
    """Move a guest game into an account with no running game. Returns the same state if nothing moved."""
    empty = not state["rounds"] and not state["buy"]
    used = guest["rounds"] or guest["buy"] or guest["teams"] != list(DEFAULT_TEAMS)
    if not empty or not used:
        return state
    moved = {k: copy.deepcopy(guest[k]) for k in ("teams", "buy", "rounds", "undo")}
    return {**state, **moved, "version": state["version"] + 1}


def apply(state, action):
    """Return a new state. The old one is left untouched on error."""
    s = copy.deepcopy(state)
    rid = action.get("rid")
    if rid and rid in s["seen"]:      # the same request arrived twice over a bad connection
        return s
    kind = action.get("action")
    before = copy.deepcopy(s["rounds"])

    if kind == "undo":
        if not s["undo"]:
            raise GameError("ما فيه شي تتراجع عنه")
        while s["undo"]:              # undo affects rounds only, never the current bid or the names
            s["rounds"] = s["undo"].pop()["rounds"]
            if s["rounds"] != before:
                break
        # Adding a round moved the bid into it, so removing that round brings the bid back
        if before and s["rounds"] == before[:-1] and not s["buy"] and not action.get("keep_buy"):
            s["buy"] = before[-1]["buy"]
    elif kind == "settings":
        _settings(s, action)
    elif kind == "rename":
        team = _int(action.get("team"), 0, 1, "الفريق")
        s["teams"][team] = _name(action.get("name"))
    else:
        if kind == "buy":
            s["buy"] = _buy(action.get("buy"))
        elif kind == "add":
            pts = _pts(action.get("pts"))
            if pts == [0, 0]:
                raise GameError("اكتب نقاط الجولة أول")
            s["rounds"].append({"id": uuid.uuid4().hex[:8], "buy": s["buy"], "pts": pts})
            s["buy"] = None
        elif kind == "edit":
            r = _round(s, action.get("id"))
            r["pts"], r["buy"] = _pts(action.get("pts")), _buy(action.get("buy"))
        elif kind == "delete":
            s["rounds"].remove(_round(s, action.get("id")))
        elif kind == "new":           # a new game at any time; the current one counts if it has a winner
            w = winner(s)
            if w is not None:
                s["sakkat"][w] += 1
            s["rounds"], s["buy"] = [], None
        elif kind == "finish":
            w = winner(s)
            if w is None:
                raise GameError("الصكة ما انتهت")
            s["sakkat"][w] += 1
            s["rounds"], s["buy"] = [], None
        elif kind == "reset":
            s["rounds"], s["buy"], s["sakkat"] = [], None, [0, 0]
        else:
            raise GameError("طلب غير معروف")
        if kind in ("new", "finish"):
            s["teams"] = list(DEFAULT_TEAMS)
        if kind in ("new", "finish", "reset"):   # clean start: no undo into the previous game
            s["undo"] = []
        elif s["rounds"] != before:
            s["undo"] = (s["undo"] + [{"rounds": before}])[-UNDO_LIMIT:]

    if rid:
        s["seen"] = (s["seen"] + [str(rid)[:40]])[-100:]
    s["version"] += 1
    return s
