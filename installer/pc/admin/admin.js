"use strict";
const $ = s => document.querySelector(s);
const esc = s => String(s == null ? "" : s).replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
async function api(path, body) {
  const o = body === undefined ? {} : {method: "POST", headers: {"Content-Type": "application/json", "X-SavTV-Admin": "1"}, body: JSON.stringify(body)};
  const r = await fetch("/api/pc/" + path, o);
  let j = {}; try { j = await r.json(); } catch (e) {}
  if (!r.ok) throw new Error(j.err || ("Erreur " + r.status));
  return j;
}
function toast(t, ms) { const e = $("#toast"); e.textContent = t; e.hidden = false; clearTimeout(e._t); e._t = setTimeout(() => e.hidden = true, ms || 3500); }
function ago(t) { const s = Date.now() / 1000 - t; if (s < 90) return "à l'instant"; if (s < 3600) return "il y a " + Math.round(s / 60) + " min"; if (s < 86400) return "il y a " + Math.round(s / 3600) + " h"; return "il y a " + Math.round(s / 86400) + " j"; }
function tvName(ua) {
  ua = ua || ""; if (/Tizen/i.test(ua)) return "Télé Samsung"; if (/Web0S|webOS/i.test(ua)) return "Télé LG"; if (/Android|SavTV-Android|wv\)/i.test(ua)) return "Télé Android / Google TV";
  if (/Roku/i.test(ua)) return "Roku"; if (/Windows|Macintosh|iPhone|iPad/i.test(ua)) return "Ordinateur / téléphone"; return "Appareil";
}
const S = {st: null, plugins: {}};
window.SavTV = {api, toast, esc, register(name, p) { S.plugins[name] = p; renderPlugin(name); }};

async function refresh() {
  try {
    const st = await api("status"); S.st = st;
    $("#pill").className = "pill " + (st.jellyfin.ok ? "ok" : "wait");
    $("#pilltxt").textContent = st.jellyfin.ok ? "Sav TV fonctionne" : "Sav TV fonctionne · vidéos du PC en préparation";
    $("#portable").hidden = !st.portable;
    for (const id of ["#addr", "#awake", "#tvseenh", "#tvseen"]) $(id).hidden = !!st.portable;
    if (st.portable) {
      $("#tvtitle").textContent = "Regarder Sav TV";
      $("#tvintro").innerHTML = "Ici, l'appli de la télé s'ouvre dans une fenêtre de ce PC : chaînes, YouTube, Twitch, films gratuits, musique.";
      $("#addr2").innerHTML = "Une fois Sav TV installé, cette carte affiche l'adresse à taper sur la télé.";
    } else {
      $("#addr").textContent = st.ip + ":" + st.port;
      $("#addr2").innerHTML = "Ou, sur un téléphone / ordinateur du même Wi-Fi : <b>http://" + esc(st.mdns) + ":" + st.port + "</b>";
    }
    const tv = st.tvs.filter(t => Date.now() / 1000 - t.last < 30 * 86400);
    $("#tvseen").innerHTML = tv.length ? tv.map(t => `<li><div class="info"><div class="t">${esc(tvName(t.ua))}</div><div class="p">${esc(t.ip)}</div></div><span class="tag ${Date.now() / 1000 - t.last < 120 ? "ok" : ""}">${Date.now() / 1000 - t.last < 120 ? "en ce moment" : ago(t.last)}</span></li>`).join("") : '<li class="muted">Aucune pour l\'instant.</li>';
    const o = st.outils || {};
    $("#tools").textContent = "Version " + st.version + " · yt-dlp " + (o["yt-dlp"] || "?") + " · streamlink " + (o.streamlink || "?") + (st.portable ? "" : " (mis à jour automatiquement chaque jour)");
    $("#foot").textContent = "Sav TV " + st.version + " — " + st.pc;
    const d = [["PC", st.pc], ["Adresse pour la télé", st.url_tv], ["Toutes les adresses du PC", st.ips.join(", ")], ["Nom réseau", st.mdns + " (mDNS : " + st.mdns_stats.mdns + " réponses, SSDP : " + st.mdns_stats.ssdp + ")"],
      ["Jellyfin", st.jellyfin.ok ? "prêt (" + (st.jellyfin.version || "") + ")" : st.jellyfin.etape], ["En marche depuis", Math.round(st.uptime_s / 60) + " min"], ["Données", st.data],
      ["Extensions", (st.plugins || []).map(p => p.name + (p.erreur ? " (erreur)" : "")).join(", ") || "aucune"]];
    $("#diag").innerHTML = d.map(([k, v]) => `<div>${esc(k)}</div><div>${esc(v)}</div>`).join("");
    for (const p of st.plugins || []) loadPlugin(p.name);
    if (st.portable) for (const id of ["#plug-tv", "#plug-update"]) {      // mode découverte : cartes en lecture seule
      const sec = $(id); if (!sec) continue;
      sec.querySelectorAll(".pbody button").forEach(b => { b.disabled = true; b.title = "Désactivé en mode découverte"; });
      if (!sec.querySelector(".pnote")) { const n = document.createElement("p"); n.className = "pnote muted small";
        n.textContent = id === "#plug-tv" ? "Mode découverte : la recherche et l'installation sur une télé se font depuis le Sav TV installé (ici, rien n'est envoyé à la télé)."
                                          : "Mode découverte : les mises à jour se font dans le Sav TV installé."; sec.querySelector("h2").after(n); }
    }
    if (st.jellyfin.ok && !S.foldersLoaded) loadFolders();
  } catch (e) {
    $("#pill").className = "pill bad"; $("#pilltxt").textContent = "Serveur arrêté";
  }
}
const loaded = {};
function loadPlugin(n) {
  if (loaded[n]) return; loaded[n] = 1;
  const s = document.createElement("script"); s.src = "plugins/" + encodeURIComponent(n) + ".js"; s.onerror = () => {}; document.body.appendChild(s);
}
function renderPlugin(n) {
  const p = S.plugins[n]; let sec = $("#plug-" + n);
  if (!sec) { sec = document.createElement("section"); sec.className = "card"; sec.id = "plug-" + n; sec.innerHTML = "<h2></h2><div class='pbody'></div>"; $("#plug-update").before(sec); }
  if (p.title) sec.querySelector("h2").textContent = p.title;
  try { p.render(sec.querySelector(".pbody"), window.SavTV); } catch (e) { sec.querySelector(".pbody").textContent = "Erreur du module : " + e.message; }
}

async function loadFolders() {
  try {
    const v = await api("videos"); S.foldersLoaded = true;
    const types = v.types || {};
    $("#folders").innerHTML = v.folders.length ? v.folders.map(f => `<li><div class="info"><div class="t">${esc(f.name)}</div><div class="p">${f.paths.map(esc).join("<br>")}</div></div>
      <span class="tag">${esc(types[f.type] || f.type)}</span>${f.refresh === "Running" ? `<span class="tag">analyse ${Math.round(f.progress || 0)} %</span>` : ""}
      <button class="danger" data-rm="${esc(f.name)}">Retirer</button></li>`).join("") : '<li class="muted">Aucun dossier. Cliquez sur « Ajouter un dossier… » et choisissez où sont vos films.</li>';
    const c = v.counts || {};
    $("#counts").textContent = c.MovieCount != null ? `${c.MovieCount} film(s)/vidéo(s), ${c.SeriesCount} série(s), ${c.EpisodeCount} épisode(s) trouvés.` : "";
    if (v.folders.some(f => f.refresh === "Running")) setTimeout(loadFolders, 4000);
  } catch (e) { $("#folders").innerHTML = `<li class="muted">${esc(e.message)}</li>`; setTimeout(loadFolders, 5000); }
}
$("#folders").addEventListener("click", async ev => {
  const n = ev.target.dataset.rm; if (!n) return;
  if (!confirm("Retirer « " + n + " » de Sav TV ? (les fichiers ne sont pas supprimés)")) return;
  try { await api("videos/remove", {name: n}); toast("Dossier retiré"); loadFolders(); } catch (e) { toast(e.message); }
});
$("#btnscan").onclick = async () => { try { await api("videos/scan", {}); toast("Analyse lancée"); setTimeout(loadFolders, 1500); } catch (e) { toast(e.message); } };

// ---- sélecteur de dossier
const PK = {path: ""};
async function pkGo(p) {
  try {
    const r = await api("fs?path=" + encodeURIComponent(p || "")); PK.path = r.path; PK.parent = r.parent;
    $("#pkpath").textContent = r.path || "Emplacements";
    let h = r.path ? `<li data-p="${esc(r.parent || "")}"><span class="ic">↩</span><div class="info"><div class="t">Remonter</div></div></li>` : "";
    h += r.dirs.map(d => `<li data-p="${esc(d.path)}"><span class="ic">${d.kind === "drive" ? "💽" : d.kind === "place" ? "⭐" : "📁"}</span><div class="info"><div class="t">${esc(d.name)}</div>${d.kind !== "dir" ? `<div class="p">${esc(d.path)}${d.free_go != null ? " — " + d.free_go + " Go libres sur " + d.total_go : ""}</div>` : ""}</div></li>`).join("");
    $("#pkdirs").innerHTML = h || '<li class="muted">Aucun sous-dossier.</li>';
    $("#pkinfo").textContent = r.path ? (r.videos ? r.videos + " vidéo(s) directement dans ce dossier" : "Pas de vidéo directement ici (les sous-dossiers comptent aussi)") : "Choisissez un emplacement";
    $("#pkok").disabled = !r.path;
  } catch (e) { toast(e.message); }
}
$("#pkdirs").addEventListener("click", ev => { const li = ev.target.closest("li[data-p]"); if (li) pkGo(li.dataset.p); });
$("#btnadd").onclick = () => { $("#picker").hidden = false; pkGo(""); };
$("#pkclose").onclick = () => $("#picker").hidden = true;
$("#pkok").onclick = async () => {
  $("#pkok").disabled = true;
  try { const r = await api("videos/add", {path: PK.path, type: $("#pktype").value}); $("#picker").hidden = true; toast(r.deja ? "Ce dossier est déjà dans Sav TV" : "Dossier ajouté : analyse en cours"); S.foldersLoaded = false; loadFolders(); }
  catch (e) { toast(e.message); $("#pkok").disabled = false; }
};
$("#btnlogs").onclick = async () => {
  try { const l = await api("logs?n=120"); const e = $("#logs"); e.hidden = false; e.textContent = "— Sav TV PC —\n" + l.pc.join("\n") + "\n\n— Relais —\n" + l.relais.join("\n"); } catch (e) { toast(e.message); }
};
// ---- comptes : page « foyer » du relais (savtv_accounts), si présente
async function foyer() {
  try {
    const r = await fetch("/foyer/profil.json"); if (!r.ok) return;
    const b = $("#plug-accounts .pbody"); if (b.querySelector("iframe")) return;
    b.innerHTML = '<iframe src="/foyer/pc" title="Comptes" style="width:100%;border:0;min-height:420px;border-radius:12px;background:transparent"></iframe>';
    const f = b.querySelector("iframe");
    const fit = () => { try { f.style.height = Math.max(420, f.contentDocument.documentElement.scrollHeight + 8) + "px"; } catch (e) {} };
    f.onload = () => { fit(); setInterval(fit, 1500); };
  } catch (e) {}
}
async function power() {
  try {
    const s = S.st || await api("status"); if (s.portable) return;      // mode découverte : on ne touche pas aux réglages du PC
    const p = await api("power"); if (p.secteur_min == null) return;
    $("#power").hidden = false;
    $("#powertxt").textContent = p.secteur_min ? "Mise en veille du PC sur secteur : après " + p.secteur_min + " min sans activité." : "Le PC ne se met jamais en veille sur secteur.";
    $("#btnpower").hidden = !p.secteur_min;
  } catch (e) {}
}
$("#btnpower").onclick = async () => { try { await api("power", {never: true}); toast("Mise en veille désactivée (sur secteur)"); power(); } catch (e) { toast(e.message); } };
// ---- l'appli de la télé dans une fenêtre du PC (16:9, clavier = télécommande)
function watch() {
  // fenêtre native Sav TV (WebView2) : 2e fenêtre gérée par l'appli ; sinon fenêtre surgissante du navigateur
  if (window.pywebview && window.pywebview.api && window.pywebview.api.regarder) { window.pywebview.api.regarder(); return; }
  const w = Math.min(1600, Math.round(screen.availWidth * 0.8)), h = Math.round(w * 9 / 16);
  const win = window.open("/app/index.html", "savtv_tele", "popup,width=" + w + ",height=" + h + ",left=" + Math.round((screen.availWidth - w) / 2) + ",top=" + Math.max(0, Math.round((screen.availHeight - h) / 2 - 20)));
  if (win) win.focus(); else toast("La fenêtre n'a pas pu s'ouvrir : autorisez les fenêtres pop-up pour localhost.", 6000);
}
$("#btnwatch").onclick = watch; $("#btnwatch2").onclick = watch;
refresh(); foyer(); power(); setInterval(refresh, 5000);
