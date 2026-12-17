/* Sav TV — carte « Installer Sav TV sur une télé » (module savtv_tvsetup, extension « tv »). */
(function () {
"use strict";
const NAME = "tv";
const PLAT = {samsung: "Samsung", lg: "LG", android: "Android TV / Google TV", firetv: "Fire TV", roku: "Roku",
  hisense: "Hisense", philips: "Philips", panasonic: "Panasonic", cast: "Chromecast", apple: "Apple TV", samsung_legacy: "Samsung (ancienne)", unknown: "Appareil"};
const GUIDE = {samsung: "samsung", lg: "lg", android: "android", firetv: "android"};
const CSS = `
.tvp .tvl li{align-items:flex-start}.tvp .tvl .ic{width:42px;height:42px;border-radius:11px;background:#2b2b38;display:flex;align-items:center;justify-content:center;font-size:20px;flex:none}
.tvp .step{background:var(--card2);border-radius:14px;padding:16px 18px;margin-top:12px}
.tvp .step h4{margin:0 0 8px;font-size:16px}.tvp .step ol{margin:6px 0 10px 20px;padding:0}.tvp .step li{margin:4px 0}
.tvp .step img{max-width:100%;border-radius:12px;margin:8px 0;border:1px solid #2a2a36}
.tvp .bar{height:8px;border-radius:9px;background:#0b0b10;overflow:hidden;margin:10px 0 6px}.tvp .bar i{display:block;height:100%;background:var(--acc);transition:width .4s}
.tvp input[type=text]{background:#0b0b10;border:1px solid #33333f;color:var(--txt);border-radius:10px;padding:9px 12px;font:15px inherit;font-family:inherit;min-width:260px}
.tvp .ev{font-size:13px;color:var(--mut);max-height:150px;overflow:auto;margin-top:6px}.tvp .ev div{padding:1px 0}
.tvp .ev .fail{color:var(--bad)}.tvp .ev .warn{color:var(--warn)}.tvp .ev .ok{color:var(--ok)}
.tvp .gd{background:#0f0f15;border-radius:14px;padding:6px 18px 14px;margin-top:12px;max-height:520px;overflow:auto}
.tvp .gd img{max-width:100%;border-radius:10px}.tvp .gd table{border-collapse:collapse}.tvp .gd td,.tvp .gd th{border:1px solid #33333f;padding:6px 8px;font-size:13px}
.tvp a{color:#64a8ff}.tvp .tag.bad{color:var(--bad)}.tvp .tag.warn{color:var(--warn)}
.card.tvp-deep{box-shadow:0 0 0 2px var(--acc);scroll-margin-top:112px}`;
let api, toast, esc, root, S = {scan: null, job: null, answers: {}, tv: null, since: 0, timer: 0, events: []};

function plat(t) { return PLAT[t.platform] || t.platform || "?"; }
function icon(t) { return {samsung: "📺", lg: "📺", android: "🤖", firetv: "🔥", roku: "📡", cast: "📡", apple: "🍏"}[t.platform] || "🖥️"; }
function title(t) { return [t.brand, t.model].filter(Boolean).join(" ") || t.name || t.ip; }

async function render(el, sav) {
  api = sav.api; toast = sav.toast; esc = sav.esc; root = el;
  if (!document.getElementById("tvp-css")) { const s = document.createElement("style"); s.id = "tvp-css"; s.textContent = CSS; document.head.appendChild(s); }
  el.classList.add("tvp");
  el.innerHTML = `<p class="muted">L'appli Sav TV s'installe sur les télés <b>Samsung</b> (2017 et plus), <b>LG</b>, <b>Android TV / Google TV</b> et <b>Fire TV</b>.
    Pour les autres, le PC explique comment ouvrir Sav TV dans le navigateur de la télé. La télé doit être <b>allumée</b> et sur la même box que le PC.</p>
    <div class="row"><button id="tvp-scan">Chercher les télés</button><button class="ghost" id="tvp-deep">Recherche approfondie</button>
      <span class="grow"></span><a href="#" id="tvp-help" class="small">Guide complet</a></div>
    <ul class="list tvl" id="tvp-list"></ul>
    <div id="tvp-flow"></div>
    <h3>Télés où Sav TV est installée</h3><ul class="list" id="tvp-inst"><li class="muted">Aucune pour l'instant.</li></ul>
    <div id="tvp-guide"></div>`;
  el.querySelector("#tvp-scan").onclick = () => scan(false);
  el.querySelector("#tvp-deep").onclick = () => scan(true);
  el.querySelector("#tvp-help").onclick = e => { e.preventDefault(); guide("index"); };
  await state();
  auto();
  if (!window.__tvpHash) { window.__tvpHash = 1; window.addEventListener("hashchange", auto); }
}

// lien profond /admin/#tele (raccourci « Installer Sav TV sur une télé ») : carte en vue, recherche lancée
async function auto() {
  if (!/^#(tele|tv)$/.test(location.hash)) return;
  const sec = root.closest("section") || root;
  sec.classList.add("tvp-deep"); sec.scrollIntoView({block: "start"});
  try { if ((await api("status")).portable) return; } catch (e) { return; }      // mode découverte : rien n'est cherché
  if (S.job || root.querySelector("#tvp-scan").disabled) return;
  await scan(false);
  sec.scrollIntoView({block: "start"});
}

async function state() {
  try {
    const st = await api(NAME + "/state");
    if (st.scan && st.scan.t) { S.scan = st.scan; list(); }
    const ins = root.querySelector("#tvp-inst");
    ins.innerHTML = st.installed.length ? st.installed.map(t => `<li><div class="info"><div class="t">${esc(t.name || title(t))}</div>
      <div class="p">${esc(plat(t))} · ${esc(t.ip)}${t.pkg_version ? " · version " + esc(t.pkg_version) : ""}</div></div>
      <span class="tag ok">installée</span></li>`).join("") : `<li class="muted">Aucune pour l'instant.</li>`;
    if (st.jobs.length && !S.job) follow(st.jobs[0].id, null);
  } catch (e) { root.querySelector("#tvp-list").innerHTML = `<li class="muted">${esc(e.message)}</li>`; }
}

async function scan(deep) {
  const b = root.querySelector("#tvp-scan"); b.disabled = true; b.textContent = "Recherche…";
  root.querySelector("#tvp-list").innerHTML = `<li class="muted">Recherche des télés sur le réseau (${deep ? "environ 15" : "environ 5"} secondes)…</li>`;
  try { S.scan = await api(NAME + "/scan", {deep}); list(); }
  catch (e) { toast(e.message); }
  b.disabled = false; b.textContent = "Chercher à nouveau";
}

function list() {
  const L = root.querySelector("#tvp-list"), tvs = (S.scan && S.scan.tvs) || [];
  if (S.scan && S.scan.err) { L.innerHTML = `<li class="muted">Erreur : ${esc(S.scan.err)}</li>`; return; }
  if (!tvs.length) { L.innerHTML = `<li class="muted">Aucune télé trouvée. Allumez la télé, vérifiez qu'elle est sur la même box que le PC, puis essayez la recherche approfondie.</li>`; return; }
  L.innerHTML = tvs.map((t, i) => {
    const what = t.install === "web" || t.install === "cast" || t.install === "none" ? "Voir comment faire" : "Installer Sav TV";
    const tag = t.protected ? `<span class="tag bad">protégée</span>` : (t.dev_mode ? `<span class="tag ok">mode développeur actif</span>` : "");
    return `<li><div class="ic">${icon(t)}</div><div class="info"><div class="t">${esc(title(t))}${t.name && t.name !== t.model ? " · « " + esc(t.name) + " »" : ""}</div>
      <div class="p">${esc(plat(t))}${t.os && t.os !== plat(t) ? " · " + esc(t.os) : ""}${t.os_version ? " " + esc(t.os_version) : ""} · ${esc(t.ip)}</div>
      <div class="p">${esc(t.install_label || "")}</div></div>${tag}
      <button data-i="${i}" ${t.protected ? "disabled" : ""}>${what}</button></li>`;
  }).join("");
  L.querySelectorAll("button[data-i]").forEach(b => b.onclick = () => start(tvs[+b.dataset.i], {}));
}

async function start(tv, answers) {
  const same = S.tv && S.tv.ip === tv.ip;
  S.tv = tv; S.answers = Object.assign({}, same ? S.answers : {}, answers);
  const web = ["web", "cast", "none"].includes(tv.install);
  flow(`<div class="step"><h4>${esc(title(tv))}</h4><div class="bar"><i style="width:3%"></i></div><div class="muted" id="tvp-msg">Préparation…</div><div class="ev" id="tvp-ev"></div></div>`);
  try { const r = await api(NAME + "/install", {ip: tv.ip, tv, answers: S.answers, web}); follow(r.job, tv); }
  catch (e) { flow(`<div class="step"><h4>Impossible de lancer l'installation</h4><p>${esc(e.message)}</p></div>`); }
}

function follow(id, tv) {
  S.job = id; S.since = 0; S.events = []; if (tv) S.tv = tv;
  clearTimeout(S.timer);
  const tick = async () => {
    let j;
    try { j = await api(NAME + "/job/" + id + "?since=" + S.since); } catch (e) { S.timer = setTimeout(tick, 2000); return; }
    S.since = j.n; S.events = S.events.concat(j.events);
    if (!root.querySelector("#tvp-ev")) flow(`<div class="step"><h4>${esc(S.tv ? title(S.tv) : j.ip)}</h4><div class="bar"><i></i></div><div class="muted" id="tvp-msg"></div><div class="ev" id="tvp-ev"></div></div>`);
    const bar = root.querySelector("#tvp-flow .bar i"); if (bar) bar.style.width = Math.max(3, j.pct || 0) + "%";
    const m = root.querySelector("#tvp-msg"); if (m) m.textContent = j.msg || "";
    const ev = root.querySelector("#tvp-ev");
    if (ev) { ev.innerHTML = S.events.slice(-30).map(e => `<div class="${esc(e.status)}">${e.status === "ok" ? "✓" : e.status === "fail" ? "✗" : e.status === "warn" ? "!" : "…"} ${esc(e.msg || e.step)}</div>`).join(""); ev.scrollTop = 1e6; }
    if (j.status === "run") { S.timer = setTimeout(tick, 1200); return; }
    S.job = null; done(j.result || {});
  };
  tick();
}

async function img(name) {
  if (!name) return "";
  try { const r = await api(NAME + "/img/" + encodeURIComponent(name)); return `<img alt="" src="${r.data}">`; } catch (e) { return ""; }
}
function steps(a) { return a && a.length ? "<ol>" + a.map(s => `<li>${esc(s)}</li>`).join("") + "</ol>" : ""; }

async function done(r) {
  const tv = S.tv || r.tv || {};
  if (r.status === "ok" && r.fallback) {
    flow(`<div class="step"><h4>${esc(r.title || "Sav TV dans le navigateur de la télé")}</h4>${steps(r.steps)}
      ${r.url ? `<p class="muted small">Adresse complète : <b>${esc(r.url)}</b></p>` : ""}${(r.tips || []).map(t => `<p class="muted small">${esc(t)}</p>`).join("")}
      ${await img("navigateur.png")}</div>`);
    return;
  }
  if (r.status === "ok") {
    flow(`<div class="step"><h4>✓ Sav TV est installée sur ${esc(title(tv))}</h4>
      <p>Sur la télé : ouvrez la liste des applis et lancez <b>Sav TV</b>. Elle trouve le PC toute seule.</p>
      ${(r.notes || []).map(n => `<p class="muted small">${esc(n)}</p>`).join("")}
      <div class="row"><button class="ghost" id="tvp-close">Fermer</button></div></div>`);
    root.querySelector("#tvp-close").onclick = () => flow("");
    toast("Sav TV installée"); state(); return;
  }
  if (r.status === "need_user") {
    const f = r.field, k = r.kind || "text";
    let form = "";
    if (k === "confirm") form = `<div class="row"><button id="tvp-yes">Oui, continuer</button><button class="ghost" id="tvp-no">Non</button></div>`;
    else if (f) form = `<div class="row"><input type="text" id="tvp-val" autocomplete="off" placeholder="${k === "adb_pair" ? "code à 6 chiffres (et IP:port affichés)" : k === "port" ? "numéro de port" : ""}">
      <button id="tvp-go">Continuer</button></div>`;
    else form = `<div class="row">${r.url ? `<button id="tvp-url">Ouvrir la page Samsung</button>` : ""}<button id="tvp-go">C'est fait, continuer</button>
      <button class="ghost" id="tvp-web">Plutôt le navigateur de la télé</button></div>`;
    flow(`<div class="step"><h4>${esc(r.msg || "À faire sur la télé")}</h4>${steps(r.steps)}${await img(r.image)}${form}
      <p class="muted small"><a href="#" id="tvp-g">Guide complet ${esc(plat(tv))}</a></p></div>`);
    const q = s => root.querySelector(s);
    if (q("#tvp-url")) { q("#tvp-url").onclick = () => window.open(r.url, "_blank"); if (r.url) window.open(r.url, "_blank"); }
    if (q("#tvp-go")) q("#tvp-go").onclick = () => { const a = {}; if (f) { const v = (q("#tvp-val") || {}).value || ""; if (!v.trim()) { toast("Remplissez le champ"); return; } a[f] = v.trim(); } start(tv, a); };
    if (q("#tvp-val")) q("#tvp-val").onkeydown = e => { if (e.key === "Enter") q("#tvp-go").click(); };
    if (q("#tvp-yes")) q("#tvp-yes").onclick = () => start(tv, {[f]: true});
    if (q("#tvp-no")) q("#tvp-no").onclick = () => flow("");
    if (q("#tvp-web")) q("#tvp-web").onclick = () => start(Object.assign({}, tv, {install: "web"}), {});
    q("#tvp-g").onclick = e => { e.preventDefault(); guide(GUIDE[tv.platform] || "autres"); };
    return;
  }
  const fb = r.fallback || {};
  flow(`<div class="step"><h4>✗ ${esc(r.msg || "L'installation n'a pas abouti")}</h4>${r.hint ? `<p>${esc(r.hint)}</p>` : ""}
    <div class="row"><button id="tvp-retry">Réessayer</button><button class="ghost" id="tvp-close">Fermer</button></div>
    ${fb.steps ? `<h4 style="margin-top:16px">En attendant : ${esc(fb.title || "")}</h4>${steps(fb.steps)}` : ""}
    ${r.detail ? `<details><summary class="muted small">Détails techniques</summary><pre>${esc(r.detail)}</pre></details>` : ""}</div>`);
  root.querySelector("#tvp-retry").onclick = () => start(tv, {});
  root.querySelector("#tvp-close").onclick = () => flow("");
}

function flow(h) { const f = root.querySelector("#tvp-flow"); f.innerHTML = h; if (h) f.scrollIntoView({behavior: "smooth", block: "nearest"}); }

async function guide(name) {
  const g = root.querySelector("#tvp-guide");
  g.innerHTML = `<div class="gd"><p class="muted">Chargement du guide…</p></div>`;
  try {
    const r = await api(NAME + "/guide/" + name);
    g.innerHTML = `<div class="gd"><div class="row" style="justify-content:flex-end;margin-top:10px"><button class="ghost" id="tvp-gclose">Fermer le guide</button></div>${r.html}</div>`;
    g.querySelector("#tvp-gclose").onclick = () => g.innerHTML = "";
    g.querySelectorAll("a[data-guide]").forEach(a => a.onclick = e => { e.preventDefault(); guide(a.dataset.guide); });
    g.scrollIntoView({behavior: "smooth", block: "start"});
  } catch (e) { g.innerHTML = `<div class="gd"><p>${esc(e.message)}</p></div>`; }
}

window.SavTV.register(NAME, {title: "Installer Sav TV sur une télé", render});
})();
