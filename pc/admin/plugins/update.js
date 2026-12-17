"use strict";
(function () {
  let timer = null;
  function draw(el, S, s, msg) {
    const tv = s.teles ? `<div>Télés</div><div>${S.esc(s.teles)}</div>` : "";
    el.querySelector(".maj").innerHTML = `
      <div class="kv"><div>Version installée</div><div><b>${S.esc(s.version || "?")}</b></div>
      <div>Dernière version publiée</div><div>${S.esc(s.derniere || "?")}</div>
      <div>Dernière vérification</div><div>${S.esc(s.verifie || "jamais")}</div>${tv}</div>
      <div class="row"><button id="majgo" ${s.occupe ? "disabled" : ""}>Mettre à jour</button>
      <span class="muted">${S.esc(s.occupe ? "En cours : " + s.occupe + "…" : (msg || s.attente || "Vérification automatique au démarrage du PC puis toutes les heures, jamais pendant un film."))}</span></div>
      <details><summary class="muted small">Journal</summary><pre>${S.esc((s.journal || []).join("\n"))}</pre></details>`;
    el.querySelector("#majgo").onclick = async () => {
      try { const r = await S.api("update/lancer", {}); load(el, S, r.message); } catch (e) { S.toast(e.message); }
    };
  }
  async function load(el, S, msg) {
    clearTimeout(timer);
    try { const s = await S.api("update"); draw(el, S, s, msg); timer = setTimeout(() => load(el, S), s.occupe ? 3000 : 60000); }
    catch (e) { timer = setTimeout(() => load(el, S), 10000); }
  }
  SavTV.register("update", {
    title: "Mises à jour",
    render(el, S) {
      if (!el.querySelector(".maj")) { const d = document.createElement("div"); d.className = "maj"; el.appendChild(d); }
      load(el, S);
    }
  });
})();
