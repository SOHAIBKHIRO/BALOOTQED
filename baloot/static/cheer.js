/* Winner card: trophy, winning team and final score */
const TROPHY = `<svg viewBox="0 0 100 100" aria-hidden="true"><defs><linearGradient id="gold" x1="0" x2="1">
<stop offset="0" stop-color="#f0a92b"/><stop offset=".4" stop-color="#ffe9a3"/><stop offset="1" stop-color="#e2901a"/></linearGradient></defs>
<path d="M27 19H11c0 20 8 31 23 33M73 19h16c0 20-8 31-23 33" fill="none" stroke="url(#gold)" stroke-width="6" stroke-linecap="round"/>
<path d="M24 9h52v20c0 22-11 35-26 35S24 51 24 29z" fill="url(#gold)"/><rect x="20" y="6" width="60" height="8" rx="4" fill="#ffe08a"/>
<path d="M45 62h10l3 15H42z" fill="#d98a1c"/><rect x="33" y="75" width="34" height="8" rx="3" fill="url(#gold)"/>
<rect x="26" y="83" width="48" height="12" rx="3" fill="#7a3f1d"/>
<path d="M50 21l4.4 9 9.9 1.4-7.2 7 1.7 9.8L50 43.600l-8.800 4.600 1.700-9.800-7.200-7 9.900-1.400z" fill="#fff" opacity=".92"/></svg>`;
function cheerCard(team, own, other) {
  const card = document.createElement("div");
  card.className = "cheer";
  card.innerHTML = '<div class="rays"></div>' + TROPHY + '<div class="t">مبروك الفوز بالصكة</div><div class="w"></div><div class="p"></div>';
  const w = card.querySelector(".w");
  w.textContent = team;
  w.classList.toggle("long", team.length > 14);
  card.querySelector(".p").textContent = `${own} مقابل ${other}`;
  const colors = ["--highlight", "--accent", "--team-2", "--card-text", "--red"];
  for (let i = 0; i < 26; i++) {
    const c = document.createElement("i");
    c.className = "c";
    c.style.cssText = `left:${(i * 37) % 100}%;background:var(${colors[i % 5]});animation-delay:${-(i * 0.71) % 3}s;animation-duration:${2.6 + (i % 5) * 0.35}s`;
    card.querySelector(".rays").after(c);
  }
  return card;
}
