const $ = (s, r = document) => r.querySelector(s);
const TYPE = { sun: "صن", hokm: "حكم", ashkal: "أشكل" };
const SUIT = { spade: ["سبيت", "♠"], heart: ["هاص", "♥"], diamond: ["ديمن", "♦"], club: ["شريا", "♣"] };
let S = null, draft = null, busy = false, offline = false, loggedIn = false;

function h(tag, props = {}, ...kids) {
  const { data, ...rest } = props;
  const e = Object.assign(document.createElement(tag), rest);
  Object.assign(e.dataset, data || {});
  e.append(...kids);
  return e;
}
const sym = (k) => h("span", { className: "sym" + (k === "heart" || k === "diamond" ? " red" : "") }, SUIT[k][1] + "\uFE0E");
const buyParts = (b) => b ? [TYPE[b.type] + " ", ...(b.suit ? [sym(b.suit), " "] : []), "· " + S.teams[b.team]] : ["بدون مشترى"];
const num = (v) => {
  v = v.trim().replace(/[٠-٩]/g, (d) => "٠١٢٣٤٥٦٧٨٩".indexOf(d));
  return v === "" ? 0 : /^\d+$/.test(v) ? Number(v) : NaN;
};

let toastTimer;
function toast(text, bad) {
  const t = $("#toast");
  t.textContent = text;
  t.className = "on" + (bad ? " bad" : "");
  clearTimeout(toastTimer);
  if (!offline) toastTimer = setTimeout(() => (t.className = ""), 2600);
}
function setOffline(v) {
  if (v === offline) return;
  offline = v;
  v ? toast("انقطع الاتصال، نحاول من جديد…", true) : toast("رجع الاتصال");
}

async function post(url, body) {
  const r = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body), signal: AbortSignal.timeout(8000) });
  const j = await r.json().catch(() => ({ error: "السيرفر يشتغل الحين، حاول بعد لحظات" }));
  if (!r.ok) throw Object.assign(new Error(j.error), { status: r.status });
  return j;
}

const take = (next) => { if (!S || next.version >= S.version) S = next; };
/* Guests: the game lives in the browser and the server only computes it */
let guest = false, guestToken = null, queue = Promise.resolve();
const loadToken = () => { try { return localStorage.getItem("guest") || guestToken; } catch { return guestToken; } };
function saveToken(t) {
  guestToken = t;
  try { t ? localStorage.setItem("guest", t) : localStorage.removeItem("guest"); } catch { /* private browsing: keep it in memory */ }
}
async function guestPost(action) {
  try {
    const r = await post("/api/guest", { token: loadToken(), action });
    saveToken(r.token);
    return r.state;
  } catch (e) {
    if (e.status === 410) { saveToken(null); location.reload(); }
    throw e;
  }
}
function send(body) {
  if (!guest) return post("/api/action", body);
  return queue = queue.catch(() => {}).then(() => guestPost(body)); // one at a time, so no action is lost
}

let pending = null; // a retried action keeps its id, so it is never counted twice
async function act(action, data = {}) {
  if (busy) return false;
  busy = true;
  const key = JSON.stringify([action, data]);
  if (pending?.key !== key) pending = { key, rid: Date.now() + "-" + Math.random().toString(36).slice(2) };
  try {
    take(await send({ action, ...data, rid: pending.rid }));
    pending = null;
    setOffline(false);
    render();
    return true;
  } catch (e) {
    if (e.status === 401) showLogin();
    if (e.status) {
      if (e.status < 500) pending = null; // a server error may come after saving, so retry with the same id
      toast(e.message, true);
    }
    else toast("ما وصلت للسيرفر، حاول مرة ثانية", true);
    return false;
  } finally { busy = false; }
}

/* ---------- Scoring ---------- */
function picker(cur, onChange) { // bid steps: suit (Hokm only), then team
  if (cur.type === "hokm" && !cur.suit)
    return [h("p", {}, "اختر الشكل"), h("div", { className: "row" }, ...Object.keys(SUIT).map((k) =>
      h("button", { type: "button", onclick: () => onChange({ ...cur, suit: k }) }, sym(k), h("br"), SUIT[k][0])))];
  return [h("p", {}, TYPE[cur.type] + " ", ...(cur.suit ? [sym(cur.suit)] : []), " لمين؟"),
    h("div", { className: "row" }, ...S.teams.map((t, i) =>
      h("button", { type: "button", onclick: () => onChange({ ...cur, team: i }) }, t)))];
}
function renderStep() {
  const type = draft?.type || S.buy?.type;
  document.querySelectorAll("#types button").forEach((b) => b.classList.toggle("sel", b.dataset.type === type));
  $("#undo").disabled = !draft && !S.buy;
  const box = $("#step");
  if (draft) box.replaceChildren(...picker(draft, async (d) => {
    draft = d;
    if (d.team === undefined) return renderStep();
    if (await act("buy", { buy: d })) { draft = null; renderStep(); }
    else { delete draft.team; renderStep(); }
  }));
  else if (S.buy) box.replaceChildren(h("div", { className: "done" }, h("span", {}, TYPE[S.buy.type]),
    ...(S.buy.suit ? [sym(S.buy.suit)] : []), h("span", {}, "·"), h("span", { className: "team" }, S.teams[S.buy.team])));
  else box.replaceChildren(h("p", {}, "اختر المشترى"));
}
$("#types").onclick = (e) => {
  const type = e.target.dataset.type;
  if (type) { draft = { type }; renderStep(); }
};
$("#entry").onsubmit = async (e) => {
  e.preventDefault();
  const pts = [num($("#p0").value), num($("#p1").value)];
  if (pts.some(Number.isNaN)) return toast("اكتب أرقام فقط", true);
  if (draft) return toast("كمّل اختيار المشترى أول", true);
  if (await act("add", { pts })) {
    $("#p0").value = $("#p1").value = "";
    document.activeElement.blur();
  }
};
$("#undo").onclick = () => { // bid only: step back while choosing, or clear the saved bid
  if (!draft) return act("buy", { buy: null });
  draft = draft.suit ? { type: draft.type } : null;
  renderStep();
};
$("#undoRound").onclick = () => act("undo", { keep_buy: !!draft }); // rounds only, without interrupting a new bid
const newSakka = () => confirmBox((S.winner === null
  ? "تبدأ صكة جديدة؟ الصكة الحالية ما خلصت، فتنمسح نشرتها وما تنحسب لأحد."
  : `تبدأ صكة جديدة؟ الصكة الحالية تنحسب لفريق ${S.teams[S.winner]}.`) + " وترجع أسماء الفرق للفريق الأول والثاني. ما تقدر تتراجع بعدها.", "ابدأ صكة جديدة",
  () => { draft = null; return act("new"); });
$("#new").onclick = newSakka;

for (const i of [0, 1]) { // tap a team name to edit it
  const el = $("#n" + i);
  el.onfocus = () => el.select();
  el.onkeydown = (e) => {
    if (e.key === "Escape") el.value = S.teams[i];
    if (e.key === "Enter" || e.key === "Escape") el.blur();
  };
  el.onblur = async () => {
    const name = el.value.trim();
    if (!name || name === S.teams[i]) { el.value = S.teams[i]; return; }
    $("#t" + i).textContent = name;
    try {
      take(await send({ action: "rename", team: i, name }));
    } catch (e) {
      if (e.status === 401) showLogin();
      toast(e.status ? e.message : "ما انحفظ الاسم، حاول مرة ثانية", true);
    }
    render();
  };
}
$("#handle").onclick = () => {
  const open = $("#sheet").classList.toggle("open");
  $("#handle").setAttribute("aria-expanded", open);
  if (!open) setTimeout(showLast, 300);
};

const showLast = () => { $("#log").scrollTop = $("#log").scrollHeight; }; // keep the latest round in view
let shown = -1;
function renderLog() {
  const head = h("div", { className: "line head" }, ...[S.teams[0], "المشترى", S.teams[1]].map((t) => h("span", {}, t)));
  const rows = S.rounds.map((r, i) => h("button", { className: "line", type: "button", onclick: () => editRound(r, i) },
    h("span", { className: "n" }, String(r.pts[0])),
    h("span", { className: "buy" }, !r.buy ? "–" : r.buy.suit ? sym(r.buy.suit) : TYPE[r.buy.type]),
    h("span", { className: "n" }, String(r.pts[1]))));
  $("#log").replaceChildren(head, ...(rows.length ? rows : [h("p", { className: "empty" }, "ما فيه جولات مقيّدة")]));
  if (S.rounds.length !== shown) { shown = S.rounds.length; showLast(); }
}

function dialog(...kids) {
  $("#dlg form").replaceChildren(...kids);
  $("#dlg").showModal();
}
const closeDlg = () => $("#dlg").close();
const cancelBtn = () => h("button", { type: "button", onclick: closeDlg }, "إلغاء");
function confirmBox(text, yes, fn) {
  dialog(h("p", {}, text), h("div", { className: "row" },
    h("button", { type: "button", className: "danger", onclick: async () => { if (await fn()) closeDlg(); } }, yes), cancelBtn()));
}
function editRound(r, i) {
  let buy = r.buy && { ...r.buy };
  const box = h("div", {});
  const draw = () => {
    const partial = buy && (buy.team === undefined || (buy.type === "hokm" && !buy.suit));
    box.replaceChildren(h("div", { className: "row" }, ...Object.keys(TYPE).map((t) =>
      h("button", { type: "button", className: buy?.type === t ? "sel" : "", onclick: () => { buy = { type: t }; draw(); } }, TYPE[t]))),
      ...(partial ? picker(buy, (d) => { buy = d; draw(); }) : [h("p", { style: "margin-top:8px" }, ...buyParts(buy))]));
  };
  draw();
  const inp = S.teams.map((t, k) => h("input", { inputMode: "numeric", maxLength: 3, value: r.pts[k] }));
  dialog(h("h2", {}, "تعديل الجولة " + (i + 1)), box,
    h("div", { className: "row" }, ...S.teams.map((t, k) => h("label", {}, t, inp[k]))),
    h("button", { className: "main", type: "submit" }, "حفظ التعديل"),
    h("div", { className: "row" },
      h("button", { type: "button", className: "danger", onclick: async () => { if (await act("delete", { id: r.id })) closeDlg(); } }, "حذف الجولة"), cancelBtn()));
  $("#dlg form").onsubmit = async (e) => {
    e.preventDefault();
    const pts = inp.map((x) => num(x.value));
    if (pts.some(Number.isNaN)) return toast("اكتب أرقام فقط", true);
    if (await act("edit", { id: r.id, pts, buy })) closeDlg();
  };
}

/* ---------- Bar layout ---------- */
const F = $("#settings");
let dirty = false, layout = "wide"; // one link: the bar picks its layout from the source size, and each layout has its own scale and position
try { if (localStorage.getItem("layout") === "tall") layout = "tall"; } catch { /* private browsing */ }
const place = () => (layout === "tall" ? S.tall : S);
function drawLayout() {
  const tall = layout === "tall";
  document.querySelectorAll("#layout button").forEach((b) => {
    b.classList.toggle("sel", b.dataset.layout === layout);
    b.setAttribute("aria-pressed", b.dataset.layout === layout);
  });
  $("#preview").classList.toggle("tall", tall);
  $("#obs li.tall").hidden = !tall;
  $("#ow").textContent = tall ? 1080 : 1920;
  $("#oh").textContent = tall ? 1920 : 1080;
  F.scale.max = tall ? 115 : 180;
  F.elements.top.max = tall ? 1700 : 1000;
}
$("#layout").onclick = (e) => {
  const b = e.target.closest("button");
  if (!b || b.dataset.layout === layout) return;
  layout = b.dataset.layout;
  try { localStorage.setItem("layout", layout); } catch { /* private browsing */ }
  dirty = false;
  drawLayout(); render(); fitPreview();
};
drawLayout();
const outputs = () => { F.so.value = F.scale.value + "%"; F.to.value = F.top.value + "px"; };
F.oninput = () => { dirty = true; outputs(); };
for (const r of [F.scale, F.elements.top]) { // scrolling the page over a slider must not change its value
  let before;
  r.addEventListener("pointerdown", () => (before = [r.value, dirty]), true);
  r.addEventListener("pointercancel", () => setTimeout(() => { [r.value, dirty] = before; outputs(); }));
}
F.onsubmit = async (e) => {
  e.preventDefault();
  if (await act("settings", { teams: S.teams, limit: S.limit, show_sakkat: S.show_sakkat, layout,
    scale: +F.scale.value, top: +F.elements.top.value })) {
    dirty = false; render(); toast("انحفظت");
  }
};

/* ---------- Winner ---------- */
let lastWinner, lastCount = 0; // undefined = first load, so an old win does not pop up
const closeCheer = () => $("#cheer").close();
function cheer() {
  const w = S.winner, before = lastWinner, count = S.rounds.length, added = count > lastCount;
  const same = w === before && count === lastCount;
  lastWinner = w;
  lastCount = count;
  if (before === undefined || same) return;
  closeCheer();
  if (w === null || (w === before && !added)) return; // shown after every new round while there is a winner
  const card = cheerCard(S.teams[w], S.totals[w], S.totals[1 - w]);
  card.append(h("div", { className: "row" },
    h("button", { type: "button", className: "main", onclick: newSakka }, "صكة جديدة"),
    h("button", { type: "button", onclick: closeCheer }, "إغلاق"))); // close = keep playing the same game
  $("#cheer").replaceChildren(card);
  $("#cheer").showModal();
  navigator.vibrate?.([120, 60, 220]);
}

/* ---------- Rendering ---------- */
function render() {
  if (!S) return;
  for (const i of [0, 1]) {
    if (document.activeElement !== $("#n" + i)) $("#n" + i).value = S.teams[i];
    $("#t" + i).textContent = S.teams[i];
    $("#s" + i).textContent = S.totals[i];
  }
  $("#undoRound").disabled = !S.can_undo;
  renderStep();
  renderLog();
  cheer();
  if (!dirty) {
    F.scale.value = place().scale; F.elements.top.value = place().top;
    outputs();
  }
}
const fitPreview = () => {
  $("#preview iframe").style.transform = `scale(${$("#preview").clientWidth / (layout === "tall" ? 1080 : 1920)})`;
};
function route() {
  const id = ["profile", "score", "obs"].includes(location.hash.slice(1)) ? location.hash.slice(1) : "score";
  document.querySelectorAll("#app > section").forEach((s) => (s.hidden = s.id !== id));
  document.querySelectorAll("nav a").forEach((a) => a.classList.toggle("on", a.hash === "#" + id));
  const f = $("#preview iframe");
  if (id === "obs") {
    if (!f.src && !guest) f.src = $("#url").textContent;
    fitPreview();
  }
  scrollTo(0, 0);
}
addEventListener("hashchange", route);
addEventListener("resize", () => { if (!$("#obs").hidden) fitPreview(); }); // not route(): the mobile address bar resizes the page while scrolling

$("#copy").onclick = async () => {
  try { await navigator.clipboard.writeText($("#url").textContent); toast("انتسخ الرابط"); }
  catch { getSelection().selectAllChildren($("#url")); toast("حدد الرابط وانسخه يدوياً", true); }
};

const L = $("#login");
let signup = false, needCode = false;
function drawLogin() {
  $(".main", L).textContent = signup ? "افتح الحساب" : "دخول";
  $("#mode").textContent = signup ? "عندي حساب، دخول" : "حساب جديد";
  L.password.autocomplete = signup ? "new-password" : "current-password";
  $("#codeRow").hidden = !(signup && needCode);
}
$("#mode").onclick = () => { signup = !signup; drawLogin(); };
const openLogin = (isNew) => { signup = isNew; showLogin(); scrollTo(0, 0); };
document.querySelectorAll(".signin").forEach((b) => (b.onclick = () => openLogin(false)));
document.querySelectorAll(".signup").forEach((b) => (b.onclick = () => openLogin(true)));
$("#back").onclick = () => location.reload();
function showLogin() { loggedIn = false; drawLogin(); L.hidden = false; $("#app").hidden = true; }
L.onsubmit = async (e) => {
  e.preventDefault();
  const btn = $(".main", L);
  btn.disabled = true;
  try {
    const token = loadToken();
    const r = await post(signup ? "/api/signup" : "/api/login", { name: L.elements.name.value, password: L.password.value, code: L.code.value, token });
    if (r.moved) saveToken(null);
    location.reload(); // clean start, nothing left from a previous account
  } catch (err) { toast(err.status ? err.message : "ما وصلت للسيرفر", true); btn.disabled = false; }
};
$("#logout").onclick = async () => {
  try { await post("/api/logout", {}); location.reload(); }
  catch { toast("ما وصلت للسيرفر، حاول مرة ثانية", true); }
};
$("#chpw").onclick = () => {
  const field = (auto) => h("input", { type: "password", autocomplete: auto, required: true, maxLength: 128 });
  const old = field("current-password"), next = field("new-password");
  next.minLength = 8;
  dialog(h("h2", {}, "تغيير كلمة المرور"), h("label", {}, "الحالية", old), h("label", {}, "الجديدة (8 خانات أو أكثر)", next),
    h("button", { className: "main", type: "submit" }, "حفظ"), cancelBtn());
  $("#dlg form").onsubmit = async (e) => {
    e.preventDefault();
    try { await post("/api/password", { old: old.value, new: next.value }); closeDlg(); toast("تغيرت، والأجهزة الثانية تحتاج دخول من جديد"); }
    catch (err) { toast(err.status ? err.message : "ما وصلت للسيرفر", true); }
  };
};

async function tick() {
  if (!loggedIn) return;
  if (!busy) try {
    const r = await fetch("/api/state" + (S ? "?v=" + S.version : ""), { signal: AbortSignal.timeout(5000) });
    if (r.status === 401) return showLogin();
    const next = r.status === 200 ? await r.json() : null;
    if (!r.ok) throw 0;
    setOffline(false);
    if (next && !busy && (!S || next.version > S.version)) { S = next; render(); }
  } catch { setOffline(true); }
  setTimeout(tick, 1000);
}
async function start() {
  let me;
  try { me = await (await fetch("/api/me")).json(); }
  catch { toast("ما وصلت للسيرفر، نحاول من جديد…", true); return setTimeout(start, 2000); }
  needCode = !!me.need_code;
  guest = !me.ok;
  document.body.classList.toggle("guest", guest);
  if (guest) {
    try { take(await guestPost()); }
    catch (e) { if (e.status !== 410) { toast("ما وصلت للسيرفر، نحاول من جديد…", true); setTimeout(start, 2000); } return; }
  } else {
    $("#me").textContent = me.name;
    $("#url").textContent = location.origin + "/o/" + me.overlay;
  }
  L.hidden = true; $("#app").hidden = false;
  if (["localhost", "127.0.0.1"].includes(location.hostname))
    $("#phone").replaceChildren("جوال الحكم (على نفس الواي فاي): ", h("b", { dir: "ltr" }, `http://${me.lan}:${location.port}`));
  route();
  if (guest) { // no polling needed, just keep the server awake while the page is open
    render();
    setInterval(() => { if (!document.hidden) fetch("/healthz").catch(() => {}); }, 5 * 60 * 1000);
  } else if (!loggedIn) { loggedIn = true; tick(); }
}
start();
