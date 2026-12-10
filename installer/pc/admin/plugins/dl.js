"use strict";
(function () {
  let timer = null;
  const ETAT = {"OK": ["ok", "Tout marche"], "à réparer": ["bad", "À réparer"], "en cours": ["wait", "Réglage en cours…"],
                "non installé": ["wait", "Non installés"], "externe": ["ok", "Gérés hors de Sav TV"]};
  function draw(el, S, s, msg) {
    const [cls, lab] = ETAT[s.etat] || ["wait", s.etat || "?"];
    const rows = (s.checks || []).map(c => `<div>${c.ok ? "✅" : "❌"} ${S.esc(c.n)}</div><div class="muted">${S.esc(c.detail || "")}</div>`).join("");
    const liens = Object.entries(s.liens || {}).map(([n, u]) => `<a href="${S.esc(u)}" target="_blank" rel="noopener">${S.esc(n)}</a>`).join(" · ");
    let info = "Films et séries choisis dans l'appli Sav TV : recherche, téléchargement puis rangement automatique dans la vidéothèque.";
    if (s.etat === "non installé") info = "Relancez l'installeur de Sav TV en gardant la case « Téléchargements » cochée.";
    if (s.etat === "externe") info = S.esc(s.detail || "");
    el.querySelector(".dlc").innerHTML = `
      <div class="row"><span class="pill ${cls}"><span class="dot"></span>${S.esc(lab)}</span>
      <span class="muted">${S.esc(s.occupe ? (s.etape || s.occupe) + "…" : (msg || s.erreur || info))}</span></div>
      ${rows ? `<div class="kv">${rows}</div>` : ""}
      <div class="row"><button id="dlfix" ${s.occupe || !s.installed || s.etat === "externe" || s.portable ? "disabled" : ""}>Réparer</button>
      ${liens ? `<span class="muted small">Réglages avancés : ${liens}</span>` : ""}</div>`;
    const b = el.querySelector("#dlfix");
    if (b) b.onclick = async () => {
      b.disabled = true;
      try { const r = await S.api("dl/reparer", {}); load(el, S, r.message); } catch (e) { S.toast(e.message); b.disabled = false; }
    };
  }
  async function load(el, S, msg) {
    clearTimeout(timer);
    try { const s = await S.api("dl"); draw(el, S, s, msg); timer = setTimeout(() => load(el, S), s.occupe ? 3000 : 30000); }
    catch (e) { timer = setTimeout(() => load(el, S), 10000); }
  }
  SavTV.register("dl", {
    title: "Téléchargements",
    render(el, S) {
      if (!el.querySelector(".dlc")) { const d = document.createElement("div"); d.className = "dlc"; el.appendChild(d); }
      load(el, S);
    }
  });
})();
