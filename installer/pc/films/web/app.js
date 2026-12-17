/* Sav TV — Films & séries (appli PC, souris). Données : /cat/* (catalogue TMDB FR, Ma liste) et /api/* (télé, vidéothèque, tâches). */
'use strict';
const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
const S = {page: '', home: {}, LI: {}, liste: null, JF: new Set(), etat: null, jobs: [], fiche: null, abos: null, drop: {i: -1, L: []}, up: null, pend: null, heroT: 0};
const P = {
 play: 'M7 4.8v14.4L19 12z', plus: 'M12 5v14M5 12h14', check: 'M20 6 9 17l-5-5', info: 'M12 16v-4M12 8h.01', x: 'M18 6 6 18M6 6l12 12',
 left: 'm15 18-6-6 6-6', right: 'm9 18 6-6-6-6', tv: 'M3 6.5A1.5 1.5 0 0 1 4.5 5h15A1.5 1.5 0 0 1 21 6.5v9a1.5 1.5 0 0 1-1.5 1.5h-15A1.5 1.5 0 0 1 3 15.5zM8 21h8M12 17v4',
 dl: 'M12 3v12m0 0-4.5-4.5M12 15l4.5-4.5M4 17v2a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-2', up: 'M12 15V3m0 0L7.5 7.5M12 3l4.5 4.5M3 15v4a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-4',
 film: 'M4 4h16v16H4zM8 4v16M16 4v16M4 9h4M4 15h4M16 9h4M16 15h4', clap: 'M3.5 6.5h17v11h-17zM10.2 9.4v5.2l4.4-2.6z',
 lib: 'M4 19.5V5a1 1 0 0 1 1-1h3v16H5a1 1 0 0 1-1-.5zM9 4h4v16H9zM14.5 5.2l3.7-1 3.6 14.8-3.7 1z', trash: 'M4 7h16M10 11v6M14 11v6M5 7l1 13h12l1-13M9 7V4h6v3',
 star: 'm12 3 2.8 5.7 6.2.9-4.5 4.4 1 6.2L12 17.3 6.5 20.2l1-6.2L3 9.6l6.2-.9z', list: 'M8 6h13M8 12h13M8 18h13M3.5 6h.01M3.5 12h.01M3.5 18h.01',
 search: 'M11 18.5a7.5 7.5 0 1 0 0-15 7.5 7.5 0 0 0 0 15zM20.5 20.5l-4.2-4.2', ext: 'M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5',
 gift: 'M4 11h16v9H4zM3 7h18v4H3zM12 7v13M12 7S10.5 3 8 3.5 7.2 7 12 7zM12 7s1.5-4 4-3.5S16.8 7 12 7z', ticket: 'M3 8a2 2 0 0 0 0 4v4h18v-4a2 2 0 0 1 0-4V4H3zM14 4v16',
 clock: 'M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 7v5l3 2', alert: 'M12 9v4M12 17h.01M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z',
 link: 'M10 13a5 5 0 0 0 7.5.5l3-3a5 5 0 0 0-7-7l-1.7 1.7M14 11a5 5 0 0 0-7.5-.5l-3 3a5 5 0 0 0 7 7l1.7-1.7'};
const ic = (n, cls = '') => n === 'play' ? `<svg class="ico f ${cls}" viewBox="0 0 24 24"><path d="${P.play}"/></svg>` :
 n === 'info' ? `<svg class="ico ${cls}" viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="${P.info}"/></svg>` : `<svg class="ico ${cls}" viewBox="0 0 24 24"><path d="${P[n]}"/></svg>`;

/* ---------- réseau ---------- */
async function api(path, q) {
 const qs = q ? '?' + new URLSearchParams(q).toString() : '';
 try {
  const r = await fetch('/' + path + qs, {headers: {'X-SavTV': '1'}});
  const d = await r.json().catch(() => ({err: 'réponse illisible (' + r.status + ')'}));
  if (!r.ok && !d.err) d.err = 'erreur ' + r.status;
  return d;
 } catch (e) { return {err: "L'appli ne répond plus : relance « Sav TV — Films & séries »."}; }
}
const img = (u, w = 342, h = 513, m = 'cover') => u ? `/img?u=${encodeURIComponent(u)}&w=${w}&h=${h}&m=${m}` : '';
const bigbd = (u, w = 1920) => u ? img(u.replace('/w1280/', '/original/'), w, Math.round(w * 9 / 16), 'w') : '';
const logo = u => `/cat/logo?w=640&h=190&u=${encodeURIComponent(u)}`;
const kind = x => (x.id || '')[0] === 't' || x.jty === 'Series' ? 'Série' : 'Film';
const note = n => n ? String(n).replace('.', ',') : '';
const fdate = s => { if (!s) return ''; const d = new Date(s + 'T12:00:00'); return isNaN(d) ? s : d.toLocaleDateString('fr-FR', {day: 'numeric', month: 'long', year: 'numeric'}); };
const size = b => b > 1e9 ? (b / 1e9).toFixed(1).replace('.', ',') + ' Go' : Math.max(1, Math.round(b / 1e6)) + ' Mo';
const isCat = id => /^[mt]\d+$/.test(id || '');

function toast(t, type = '', ms = 3600) {
 const e = document.createElement('div'); e.className = 'toast ' + type;
 e.innerHTML = (type === 'ok' ? ic('check') : type === 'err' ? ic('alert') : ic('tv')) + '<span>' + t + '</span>';
 $('#toasts').append(e); setTimeout(() => e.remove(), ms);
}

/* ---------- Ma liste (partagée avec la télé) ---------- */
function setListe(L) { if (!Array.isArray(L)) return; S.liste = L; S.LI = {}; L.forEach(x => S.LI[x.id] = x); refreshMarks(); }
async function toggleListe(id, title) {
 const inl = !!S.LI[id];
 const r = await api('cat/liste/' + (inl ? 'del' : 'add'), {id});
 if (r.err) { toast(r.err, 'err'); return; }
 setListe(r);
 toast(inl ? `« ${esc(title || '')} » retiré de Ma liste` : `« ${esc(title || '')} » est dans Ma liste · il arrive sur la télé`, 'ok');
 if (S.page === 'liste') render();
 if (S.fiche && S.fiche.id === id) drawFicheButtons();
}
function refreshMarks() {
 $$('.card[data-id]').forEach(c => {
  const id = c.dataset.id, inl = !!S.LI[id], b = $('.acts .ls', c), m = $('.inl', c);
  if (b) { b.classList.toggle('in', inl); b.innerHTML = ic(inl ? 'check' : 'plus'); b.title = inl ? 'Retirer de Ma liste' : 'Mettre sur la télé (Ma liste)'; }
  if (inl && !m && isCat(id)) $('.po', c).insertAdjacentHTML('beforeend', `<span class="inl" title="Dans Ma liste">${ic('check')}</span>`);
  if (!inl && m) m.remove();
 });
}

/* ---------- cartes et rangées ---------- */
const REG = {};
function card(x) {
 REG[x.id] = x;
 const inl = !!S.LI[x.id], inJf = x.jf || x.j || S.JF.has(x.id), meta = [];
 if (x.n) meta.push(`<span class="st">★ ${note(x.n)}</span>`);
 meta.push(kind(x)); if (x.y) meta.push(x.y);
 const b = [];
 if (x.new) b.push(`<span class="bdg2 nw">${esc(x.new.replace(/^Nouvel épisode · /, 'Nouveau · '))}</span>`);
 if (inJf) b.push('<span class="bdg2 jf">Vidéothèque</span>');
 if (x.pl) b.push('<span class="bdg2 fr">Gratuit</span>');
 return `<div class="card" tabindex="0" data-id="${esc(x.id)}"><div class="po">${x.img ? `<img loading="lazy" decoding="async" alt="" src="${esc(img(x.img))}">` : `<div class="nt">${esc(x.t)}</div>`}
  ${b.length ? `<div class="bdgs">${b.join('')}</div>` : ''}${x.pct ? `<div class="pg"><i style="width:${x.pct}%"></i></div>` : ''}
  ${inl && isCat(x.id) ? `<span class="inl" title="Dans Ma liste">${ic('check')}</span>` : ''}
  <div class="ov">${x.d ? `<div class="od">${esc(x.d)}</div>` : ''}<div class="acts">
   ${inJf ? `<button class="pl" title="Lire sur la télé">${ic('play')}</button>` : ''}
   ${isCat(x.id) ? `<button class="ls${inl ? ' in' : ''}" title="${inl ? 'Retirer de Ma liste' : 'Mettre sur la télé (Ma liste)'}">${ic(inl ? 'check' : 'plus')}</button>` : ''}
   <button class="fi" title="Voir la fiche">${ic('info')}</button></div></div></div>
  <div class="t" title="${esc(x.t)}">${esc(x.t)}</div><div class="m">${meta.join(' · ')}${x.g ? ' · ' + esc(x.g.split(',')[0]) : ''}</div></div>`;
}
function skel(n = 8) { return Array.from({length: n}, () => '<div class="card sk"><div class="po"></div><div class="t"></div><div class="m"></div></div>').join(''); }
function row(r, i) {
 return `<section class="row" data-k="${esc(r.k)}"><h2>${esc(r.t)}${r.sub ? `<small>${esc(r.sub)}</small>` : ''}${r.items.length > 7 ? `<button class="all" data-row="${i}">Tout voir ${ic('right')}</button>` : ''}</h2>
  <div class="strip"><button class="arr l" title="Précédent">${ic('left')}</button><div class="sc">${r.items.map(card).join('')}</div><button class="arr r v" title="Suivant">${ic('right')}</button></div></section>`;
}
function wireStrips(root) {
 $$('.strip', root).forEach(s => {
  const sc = $('.sc', s), l = $('.arr.l', s), r = $('.arr.r', s);
  const upd = () => { l.classList.toggle('v', sc.scrollLeft > 10); r.classList.toggle('v', sc.scrollLeft + sc.clientWidth < sc.scrollWidth - 10); };
  l.onclick = () => sc.scrollBy({left: -sc.clientWidth * .85}); r.onclick = () => sc.scrollBy({left: sc.clientWidth * .85});
  sc.addEventListener('scroll', upd, {passive: true}); requestAnimationFrame(upd);
 });
 $$('img[loading]', root).forEach(i => { if (i.complete) i.classList.add('ld'); else i.addEventListener('load', () => i.classList.add('ld'), {once: true}); i.addEventListener('error', () => i.remove(), {once: true}); });
}
document.addEventListener('click', e => {
 const c = e.target.closest('.card[data-id]'); if (!c || c.classList.contains('sk')) return;
 const x = REG[c.dataset.id]; if (!x) return;
 if (e.target.closest('.ls')) { e.stopPropagation(); toggleListe(x.id, x.t); return; }
 if (e.target.closest('.pl')) { e.stopPropagation(); lireCard(x); return; }
 openItem(x);
});
document.addEventListener('keydown', e => { if (e.key === 'Enter' && e.target.classList?.contains('card')) e.target.click(); });

async function openItem(x) {
 if (isCat(x.id)) return openFiche(x.id, x);
 if (x.j) return openJf(x);
 if (x.pl) {   /* film / série Pluto TV : sa fiche TMDB si on la retrouve */
  const r = await api('api/resolve', {t: x.t, y: x.y || '', ty: x.pl.series ? 't' : 'm'});
  if (r.id) return openFiche(r.id, x);
  return openPluto(x);
 }
}
function lireCard(x) {
 if (x.j) return lire({jid: x.j}, x.t);
 if (isCat(x.id)) return lire({id: x.id}, x.t);
}

/* ---------- téléchargement Radarr/Sonarr ---------- */
async function dlAdd(d) {
 if (!d || !d.id) return;
 const serie = d.ty === 't', tmdb = parseInt(String(d.id).replace(/^[mt]/, ''), 10);
 const seasons = (d.seasons || []).filter(s => s.n > 0);
 let lang = localStorage.getItem('dl_lang') || 'vf', scope = 'serie';
 const langBtn = (v, t, s) => `<button class="btn${lang === v ? ' p' : ''}" data-lang="${v}" style="flex:1;flex-direction:column;height:auto;padding:12px 10px;gap:2px"><b>${t}</b><small style="opacity:.7;font-weight:600">${s}</small></button>`;
 modal(`<div class="mbox" style="max-width:560px"><button class="mx" data-close>${ic('x')}</button><h2>Télécharger « ${esc(d.t)} »</h2>
  ${serie ? `<div class="wsub" style="margin-top:14px">Quoi ?</div>
  <div style="display:flex;flex-direction:column;gap:8px;margin:8px 0 4px" id="dl-scope">
   <label class="wc" style="cursor:pointer;gap:12px;align-items:center"><input type="radio" name="sc" value="serie" checked> <div><b>Toute la série</b><small>${seasons.length} saison${seasons.length > 1 ? 's' : ''}, tous les épisodes déjà sortis</small></div></label>
   <label class="wc" style="cursor:pointer;gap:12px;align-items:center"><input type="radio" name="sc" value="saison"> <div style="flex:1"><b>Une saison</b></div><select id="dl-s1">${seasons.map(s => `<option value="${s.n}">${esc(s.t)}</option>`).join('')}</select></label>
   <label class="wc" style="cursor:pointer;gap:12px;align-items:center"><input type="radio" name="sc" value="episode"> <div style="flex:1"><b>Un épisode</b></div><select id="dl-s2">${seasons.map(s => `<option value="${s.n}">${esc(s.t)}</option>`).join('')}</select><select id="dl-e" style="max-width:200px"><option>…</option></select></label>
  </div>` : ''}
  <div class="wsub" style="margin-top:14px">Langue</div>
  <div style="display:flex;gap:10px;margin:8px 0 18px" id="dl-lang">${langBtn('vf', 'VF', 'en français')}${langBtn('vo', 'VO', 'version originale, sous-titres FR si possible')}${langBtn('any', 'Peu importe', 'le plus rapide')}</div>
  <div class="note" style="margin-bottom:16px">Sav TV choisit la version la mieux partagée (donc la plus rapide). MULTi = VF et VO dans le même fichier : tu changes la langue sur la télé.</div>
  <div style="display:flex;gap:10px"><span style="flex:1"></span><button class="btn" data-close>Annuler</button><button class="btn big p" id="dl-go">${ic('dl')}Télécharger</button></div></div>`);
 const sel = 'select{height:36px;border-radius:10px;border:0;background:#24242f;color:#fff;font:600 13px Inter,system-ui;padding:0 8px}';
 if (!$('#dl-sel-css')) document.head.append(Object.assign(document.createElement('style'), {id: 'dl-sel-css', textContent: '#modal ' + sel}));
 $$('#dl-lang [data-lang]').forEach(b => b.onclick = () => { lang = b.dataset.lang; $$('#dl-lang [data-lang]').forEach(x => x.classList.toggle('p', x === b)); });
 const pick = v => { const r = $(`#dl-scope input[value=${v}]`); if (r) { r.checked = true; scope = v; } };
 if (serie) {
  $$('#dl-scope input').forEach(r => r.onchange = () => { scope = r.value; });
  $('#dl-s1').onfocus = () => pick('saison'); $('#dl-s2').onfocus = $('#dl-e').onfocus = () => pick('episode');
  const loadEps = async () => {
   const n = $('#dl-s2').value, s = await api('cat/t/' + d.id + '/s' + n + '.json'); const e = $('#dl-e'); if (!e) return;
   const L = (s.eps || []).filter(x => !x.fut);
   e.innerHTML = L.length ? L.map(x => `<option value="${x.n}">${x.n}. ${esc(x.t)}</option>`).join('') : '<option value="">pas encore sorti</option>';
  };
  $('#dl-s2').onchange = () => { pick('episode'); loadEps(); };
  if (seasons.length) { $('#dl-s1').value = $('#dl-s2').value = seasons[seasons.length - 1].n; loadEps(); }
 }
 $('#dl-go').onclick = async () => {
  const q = {type: serie ? 'serie' : 'movie', tmdb, title: d.t, year: d.y || '', lang, scope};
  if (serie && scope === 'saison') q.s = +$('#dl-s1').value;
  if (serie && scope === 'episode') { q.s = +$('#dl-s2').value; q.e = +$('#dl-e').value; if (!q.e) { toast('Choisis un épisode déjà sorti', 'err'); return; } }
  localStorage.setItem('dl_lang', lang);
  const b = $('#dl-go'); b.disabled = true;
  const r = await fetch('/api/dl/add2', {method: 'POST', headers: {'Content-Type': 'application/json', 'X-SavTV': '1'}, body: JSON.stringify(q)}).then(x => x.json()).catch(e => ({err: String(e)}));
  if (!r.ok) { toast(esc(r.err || 'Impossible'), 'err'); b.disabled = false; return; }
  closeModal();
  const what = !serie ? '' : scope === 'episode' ? ` S${q.s}E${q.e}` : scope === 'saison' ? ` saison ${q.s}` : ' (toute la série)';
  toast(`Recherche de « ${esc(d.t)} »${what}${lang === 'vf' ? ' en VF' : lang === 'vo' ? ' en VO' : ''}… (jusqu'à une minute)`, 'ok', 5000);
  setTimeout(() => DLM.open(), 700);
 };
}


/* ---------- pages ---------- */
const ROUTES = {accueil: 1, films: 1, series: 1, liste: 1, videotheque: 1, activite: 1, reglages: 1, recherche: 1, rangee: 1};
function go(h) { if (location.hash === '#/' + h) render(); else location.hash = '#/' + h; }
window.addEventListener('hashchange', () => { closePanel(true); render(); });
function route() { const h = decodeURIComponent(location.hash.replace(/^#\/?/, '')); const [p, ...rest] = h.split('/'); return {p: ROUTES[p] ? p : 'accueil', a: rest.join('/')}; }
function render() {
 const {p, a} = route(); S.page = p; clearInterval(S.heroT);
 $$('#tabs button').forEach(b => b.classList.toggle('on', b.dataset.go === p));
 if (p !== 'recherche') { $('#q').value = ''; $('#qbox').classList.remove('has'); }
 window.scrollTo(0, 0);
 ({accueil: () => drawHome('all'), films: () => drawHome('movie'), series: () => drawHome('tv'), liste: drawListe, videotheque: drawLib,
   activite: drawJobs, reglages: drawSettings, recherche: () => drawSearch(a), rangee: () => drawRow(a)})[p]();
}

/* accueil, films, séries */
async function drawHome(f) {
 const m = $('#main');
 if (!S.home[f]) {
  m.innerHTML = `<div class="page"><div class="hero"><div class="in"><div class="kick">Chargement du catalogue…</div></div></div><div class="rows">${[0, 1, 2].map(() => `<section class="row"><h2>&nbsp;</h2><div class="strip"><div class="sc">${skel(9)}</div></div></section>`).join('')}</div></div>`;
  const r = await api('cat/home.json', {f});
  if (r.err) { m.innerHTML = `<div class="page"><div class="empty">${ic('alert')}<b>Catalogue indisponible</b>${esc(r.err)}<button class="btn" id="retry">Réessayer</button></div></div>`; $('#retry').onclick = () => drawHome(f); return; }
  S.home[f] = r;
  (r.rows || []).forEach(x => { if (x.k === 'jf') x.items.forEach(i => S.JF.add(i.id)); });
 }
 if (S.page !== {all: 'accueil', movie: 'films', tv: 'series'}[f]) return;
 const H = S.home[f], rows = H.rows.map(r => {
  const z = Object.assign({}, r);
  if (r.k === 'liste') { z.t = 'Ma liste'; z.sub = 'sur la télé'; z.items = (S.liste || r.items).filter(x => f === 'all' || x.id[0] === f[0]); }
  if (r.k === 'jf') { z.t = 'Ma vidéothèque'; z.sub = 'prêt à lire sur la télé'; }
  return z;
 }).filter(r => r.items.length);
 S.rows = rows;
 m.innerHTML = `<div class="page">${hero(H.hero || [], f)}<div class="rows">${rows.map(row).join('')}</div></div>`;
 wireStrips(m); wireHero(H.hero || []);
 $$('.row .all', m).forEach(b => b.onclick = () => go('rangee/' + f + '/' + rows[+b.dataset.row].k));
}
function hero(L, f) {
 if (!L.length) return '';
 return `<div class="hero" id="hero">${L.map((x, i) => `<div class="bg${i ? '' : ' on'}" style="background-image:url('${bigbd(x.bd)}')"></div>`).join('')}
  <div class="in" id="hero-in"></div>
  <div class="dots">${L.map((x, i) => `<button data-i="${i}" class="${i ? '' : 'on'}" style="background-image:url('${img(x.bd, 300, 169)}')" title="${esc(x.t)}"></button>`).join('')}</div></div>`;
}
function wireHero(L) {
 if (!L.length) return; let cur = 0;
 const show = i => {
  cur = (i + L.length) % L.length; const x = L[cur]; REG[x.id] = x;
  $$('#hero .bg').forEach((b, j) => b.classList.toggle('on', j === cur)); $$('#hero .dots button').forEach((b, j) => b.classList.toggle('on', j === cur));
  const inl = !!S.LI[x.id], meta = [];
  if (x.n) meta.push(`<span class="st">★ ${note(x.n)}</span>`); meta.push(`<span>${kind(x)}</span>`); if (x.y) meta.push(`<span>${x.y}</span>`); if (x.g) meta.push(`<span>${esc(x.g)}</span>`);
  $('#hero-in').innerHTML = `<div class="kick"><b>N°${cur + 1}</b> Tendance cette semaine en France</div>
   ${x.logo ? `<img class="logo" alt="${esc(x.t)}" src="${logo(x.logo)}">` : `<h2>${esc(x.t)}</h2>`}<div class="meta">${meta.join('')}</div><p class="d">${esc(x.d || '')}</p>
   <div class="bts"><button class="btn big p" data-a="fiche">${ic('info')}Voir la fiche</button>
   <button class="btn big ${inl ? 'g' : ''}" data-a="liste">${ic(inl ? 'check' : 'plus')}${inl ? 'Sur la télé · Ma liste' : 'Mettre sur la télé'}</button></div>`;
  $('#hero-in [data-a=fiche]').onclick = () => openFiche(x.id, x);
  $('#hero-in [data-a=liste]').onclick = async () => { await toggleListe(x.id, x.t); show(cur); };
 };
 show(0);
 $$('#hero .dots button').forEach(b => b.onclick = () => { show(+b.dataset.i); restart(); });
 const restart = () => { clearInterval(S.heroT); S.heroT = setInterval(() => { if (!document.hidden && !$('#panel.on') && !$('#hero:hover')) show(cur + 1); }, 9000); };
 restart();
}
function drawRow(a) {
 const [f, k] = a.split('/'), H = S.home[f], r = H && (S.rows || H.rows).find(x => x.k === k);
 if (!r) return go({all: 'accueil', movie: 'films', tv: 'series'}[f] || 'accueil');
 $('#main').innerHTML = `<div class="page"><div class="ph1"><h1>${esc(r.t)}</h1><p>${r.items.length} titres</p></div><div class="grid">${r.items.map(card).join('')}</div></div>`;
 wireStrips($('#main'));
}

/* Ma liste */
async function drawListe() {
 const m = $('#main'), f = S.lf || 'all';
 m.innerHTML = `<div class="page"><div class="ph1"><h1>Ma liste</h1><p id="ls-sub">Ce que tu veux regarder sur la télé</p><span class="sp"></span>
  <div class="chips" id="lf"><button data-f="all">Tout</button><button data-f="m">Films</button><button data-f="t">Séries</button></div></div><div id="ls-body"><div class="grid">${skel(12)}</div></div></div>`;
 $$('#lf button').forEach(b => { b.classList.toggle('on', b.dataset.f === f); b.onclick = () => { S.lf = b.dataset.f; drawListe(); }; });
 const r = await api('cat/liste.json'); if (S.page !== 'liste') return;
 if (r.err) { $('#ls-body').innerHTML = `<div class="empty">${ic('alert')}<b>Ma liste est indisponible</b>${esc(r.err)}</div>`; return; }
 setListe(r);
 const L = r.filter(x => f === 'all' || x.id[0] === f);
 const tvOk = S.etat && S.etat.relais && S.etat.relais.cat;
 $('#ls-sub').innerHTML = `${r.length} titre${r.length > 1 ? 's' : ''} · ` + (tvOk ? 'visibles sur la télé, rangée « Ma liste » de l\'accueil' : 'enregistrés pour la télé (rangée « Ma liste » à la prochaine mise à jour de Sav TV)');
 $('#ls-body').innerHTML = L.length ? `<div class="grid">${L.map(card).join('')}</div>` :
  `<div class="empty">${ic('list')}<b>${r.length ? 'Rien dans ce filtre' : 'Ta liste est vide'}</b>Cherche un film ou une série, puis clique sur <b>Mettre sur la télé</b> : il apparaîtra sur la télé dans « Ma liste ».<button class="btn a" id="ls-go">${ic('search')}Chercher un titre</button></div>`;
 if ($('#ls-go')) $('#ls-go').onclick = () => $('#q').focus();
 wireStrips($('#main'));
}

/* vidéothèque */
async function drawLib() {
 const m = $('#main');
 m.innerHTML = `<div class="page"><div class="ph1"><h1>Ma vidéothèque</h1><p id="lb-sub">Les films et séries de Jellyfin, lisibles tout de suite sur la télé</p></div>
  <div class="bigdrop" id="lb-drop" style="margin-top:16px;padding:26px 20px">${ic('up')}<b>Ajouter un film que j'ai</b><small>Glisse un fichier vidéo ici ou clique pour le choisir · il est copié dans la vidéothèque, avec son affiche sur la télé</small></div>
  <div id="lb-add"></div><div id="lb-body"><div class="grid">${skel(12)}</div></div></div>`;
 $('#lb-drop').onclick = () => pickFile(null);
 dropZone($('#lb-drop'), f => openAdd(f, null));
 const r = await api('api/lib'); if (S.page !== 'videotheque') return;
 if (r.err) { $('#lb-body').innerHTML = `<div class="empty">${ic('alert')}<b>Vidéothèque indisponible</b>${esc(r.err)}</div>`; return; }
 (r.L || []).forEach(x => S.JF.add(x.id));
 $('#lb-sub').textContent = `${(r.L || []).length} titres dans Jellyfin` + (r.lib ? ` · dossier ${r.lib.path}` : '');
 $('#lb-add').innerHTML = (r.ajouts || []).length ? `<div class="sec"><h3>Ajoutés depuis ce PC</h3><div class="added">${r.ajouts.map(a => `<div class="a">${ic('film')}<div><b>${esc(a.t)}</b> ${a.y ? '(' + esc(a.y) + ')' : ''}<br><small>${esc(a.file)}</small></div>
   <button class="btn sm" data-job="${esc(a.job)}">${ic('trash')}Retirer de la vidéothèque</button></div>`).join('')}</div></div>` : '';
 $$('#lb-add [data-job]').forEach(b => b.onclick = async () => {
  if (!confirm('Retirer ce film de la vidéothèque ? Le fichier copié sera supprimé (l\'original sur ton PC n\'est pas touché).')) return;
  const x = await api('api/import/retirer', {job: b.dataset.job}); if (x.err) toast(x.err, 'err'); else { toast(`« ${esc(x.retire)} » retiré de la vidéothèque`, 'ok'); S.home = {}; drawLib(); }
 });
 $('#lb-body').innerHTML = (r.L || []).length ? `<div class="sec"><h3>Dans Jellyfin <small>${r.L.length} titres · lisibles tout de suite sur la télé</small></h3><div class="grid libgrid">${r.L.map(card).join('')}</div></div>` :
  `<div class="empty">${ic('lib')}<b>La vidéothèque est vide</b>Ajoute un film que tu as sur ce PC, ou télécharge un film gratuit depuis sa fiche.</div>`;
 wireStrips($('#main'));
}

/* activité */
async function drawJobs() {
 const m = $('#main');
 if (!$('#jobs-page')) m.innerHTML = `<div class="page" id="jobs-page"><div class="ph1"><h1>Activité</h1><p>Copies et téléchargements vers la vidéothèque</p></div><div class="jobs" id="jobs"></div></div>`;
 const r = await api('api/jobs'); if (S.page !== 'activite') return;
 S.jobs = r.L || []; jobsBadge();
 $('#jobs').innerHTML = S.jobs.length ? S.jobs.map(jobHtml).join('') : `<div class="empty">${ic('dl')}<b>Rien en cours</b>Les films que tu ajoutes ou télécharges s'affichent ici avec leur progression.</div>`;
 $$('#jobs [data-cancel]').forEach(b => b.onclick = () => api('api/jobs/annuler', {job: b.dataset.cancel}).then(drawJobs));
 $$('#jobs [data-fiche]').forEach(b => b.onclick = () => openFiche(b.dataset.fiche));
}
const ETAT = {attente: 'En attente', prep: 'Préparation', copie: 'Copie', telechargement: 'Téléchargement', assemblage: 'Assemblage', scan: 'Ajout dans Jellyfin', ok: 'Terminé', erreur: 'Erreur', annule: 'Annulé'};
function jobHtml(j) {
 const run = !j.fin, pct = j.etat === 'scan' ? 100 : j.pct || 0;
 const info = j.total ? `${size(j.done || 0)} / ${size(j.total)}${j.vit ? ' · ' + size(j.vit) + '/s' : ''}` : '';
 return `<div class="job"><div class="po" style="background-image:url('${j.poster ? img(j.poster, 108, 162) : j.img ? img(j.img, 108, 162) : ''}')"></div><div class="tx">
  <b>${esc(j.t)}</b><span class="st ${j.retire ? '' : j.etat}">${j.retire ? 'Retiré' : ETAT[j.etat] || j.etat}</span><small>${j.kind === 'dl' ? 'Téléchargement · ' + esc(j.src || '') : 'Fichier · ' + esc(j.src || '')}${j.kind === 'dl' && j.etape ? ' — ' + esc(j.etape) : j.msg ? ' — ' + esc(j.msg) : ''}</small>
  ${run || (j.etat === 'ok' && !j.retire) ? `<div class="prog${j.etat === 'scan' || (run && !j.total && j.etat !== 'copie') ? ' ind' : ''}${j.etat === 'ok' ? ' ok' : ''}"><i style="width:${pct}%"></i></div><div class="pinfo"><span>${info}</span><span>${run ? pct + ' %' : ''}</span></div>` : ''}</div>
  ${run ? `<button class="btn sm" data-cancel="${j.job}">Annuler</button>` : `<button class="btn sm" data-fiche="${esc(j.id)}">Fiche</button>`}</div>`;
}
function jobsBadge() { const n = S.jobs.filter(j => !j.fin).length, b = $('#jobs-n'); b.textContent = n; b.classList.toggle('hide', !n); }
async function pollJobs() {
 const r = await api('api/jobs'); if (!r.L) return;
 const before = S.jobs; S.jobs = r.L; jobsBadge();
 r.L.forEach(j => { const o = before.find(z => z.job === j.job); if (o && !o.fin && j.fin) { j.etat === 'ok' ? toast(`« ${esc(j.t)} » est dans la vidéothèque · prêt sur la télé`, 'ok', 6000) : toast(`« ${esc(j.t)} » : ${esc(j.msg)}`, 'err', 7000); S.home = {}; } });
 if (S.page === 'activite') drawJobs();
 if (S.fiche) $$('#panel [data-jobof]').forEach(e => { const j = r.L.find(z => z.id === e.dataset.jobof && !z.fin && z.kind !== 'dl'); e.innerHTML = j ? jobHtml(j) : ''; });
 if (S.fiche && $('#f-dlp')) drawDlJob(S.fiche.id);
}
setInterval(() => { if (S.jobs.some(j => !j.fin) || S.up) pollJobs(); }, 1000);

/* ---------- recherche ---------- */
let qT = 0, qN = 0;
const qi = $('#q');
qi.addEventListener('input', () => {
 $('#qbox').classList.toggle('has', !!qi.value); clearTimeout(qT); const v = qi.value.trim();
 if (!v) { closeDrop(); return; }
 qT = setTimeout(() => suggest(v), 170);
});
qi.addEventListener('focus', () => { if (qi.value.trim() && S.drop.L.length) $('#drop').classList.add('on'); });
qi.addEventListener('keydown', e => {
 const L = $$('#drop .dr');
 if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); if (!L.length) return; S.drop.i = (S.drop.i + (e.key === 'ArrowDown' ? 1 : -1) + L.length) % L.length; L.forEach((d, i) => d.classList.toggle('on', i === S.drop.i)); L[S.drop.i].scrollIntoView({block: 'nearest'}); }
 else if (e.key === 'Enter') { e.preventDefault(); const d = L[S.drop.i]; if (d && S.drop.i >= 0) d.click(); else if (qi.value.trim()) { closeDrop(); go('recherche/' + encodeURIComponent(qi.value.trim())); } }
 else if (e.key === 'Escape') { closeDrop(); qi.blur(); }
});
$('#qx').onclick = () => { qi.value = ''; $('#qbox').classList.remove('has'); closeDrop(); qi.focus(); if (S.page === 'recherche') go('accueil'); };
document.addEventListener('mousedown', e => { if (!e.target.closest('.qwrap')) closeDrop(); });
function closeDrop() { $('#drop').classList.remove('on'); S.drop.i = -1; }
async function suggest(v) {
 const n = ++qN, r = await api('cat/search.json', {q: v});
 if (n !== qN || qi.value.trim() !== v) return;
 if (r.err) { $('#drop').innerHTML = `<div class="hd">${esc(r.err)}</div>`; $('#drop').classList.add('on'); return; }
 S.drop = {i: -1, L: r.res || [], q: v};
 const L = S.drop.L.slice(0, 7); L.forEach(x => REG[x.id] = x);
 const tt = new Set(L.map(x => x.t.toLowerCase())), sg = (r.sug || []).filter(s => s.toLowerCase() !== v.toLowerCase() && !tt.has(s.toLowerCase())).slice(0, 6);
 $('#drop').innerHTML = (L.length ? `<div class="hd">Films et séries</div>` + L.map(x => `<div class="dr" data-id="${esc(x.id)}">${x.img ? `<img src="${esc(img(x.img, 80, 120))}" alt="">` : '<div class="ph"></div>'}
   <div style="min-width:0"><b>${esc(x.t)}</b><small>${kind(x)}${x.y ? ' · ' + x.y : ''}${x.n ? ' · ★ ' + note(x.n) : ''}${x.g ? ' · ' + esc(x.g) : ''}</small></div>
   <div class="tg">${S.LI[x.id] ? '<span class="bdg2 ls">Ma liste</span>' : ''}${S.JF.has(x.id) ? '<span class="bdg2 jf">Vidéothèque</span>' : ''}</div></div>`).join('') +
   `<div class="dr all" data-all="1">Voir les ${r.res.length} résultats pour « ${esc(v)} »</div>` : `<div class="hd">Aucun titre pour « ${esc(v)} »</div>`) +
   (sg.length ? `<div class="hd">Suggestions</div><div class="sg">${sg.map(s => `<button>${esc(s)}</button>`).join('')}</div>` : '');
 $('#drop').classList.add('on');
 $$('#drop .dr[data-id]').forEach(d => d.onclick = () => { closeDrop(); openFiche(d.dataset.id, REG[d.dataset.id]); });
 const all = $('#drop .dr.all'); if (all) all.onclick = () => { closeDrop(); go('recherche/' + encodeURIComponent(v)); };
 $$('#drop .sg button').forEach(b => b.onclick = () => { qi.value = b.textContent; suggest(b.textContent); qi.focus(); });
}
async function drawSearch(q) {
 const m = $('#main'), f = S.sf || 'all';
 qi.value = q; $('#qbox').classList.toggle('has', !!q);
 m.innerHTML = `<div class="page"><div class="ph1"><h1>« ${esc(q)} »</h1><p id="sr-sub">Recherche…</p><span class="sp"></span><div class="chips" id="sf"><button data-f="all">Tout</button><button data-f="m">Films</button><button data-f="t">Séries</button></div></div><div id="sr"><div class="grid">${skel(14)}</div></div></div>`;
 $$('#sf button').forEach(b => { b.classList.toggle('on', b.dataset.f === f); b.onclick = () => { S.sf = b.dataset.f; drawSearch(q); }; });
 const r = await api('cat/search.json', {q}); if (S.page !== 'recherche') return;
 if (r.err) { $('#sr').innerHTML = `<div class="empty">${ic('alert')}<b>Recherche impossible</b>${esc(r.err)}</div>`; $('#sr-sub').textContent = ''; return; }
 const L = (r.res || []).filter(x => f === 'all' || x.id[0] === f);
 $('#sr-sub').textContent = `${L.length} résultat${L.length > 1 ? 's' : ''}` + ((r.sug || []).length ? ' · aussi : ' + r.sug.slice(0, 4).join(', ') : '');
 $('#sr').innerHTML = L.length ? `<div class="grid">${L.map(card).join('')}</div>` : `<div class="empty">${ic('search')}<b>Aucun titre trouvé</b>Essaie le titre original, ou le nom d'un acteur.</div>`;
 wireStrips($('#main'));
}

/* ---------- fiche (panneau à droite) ---------- */
const panel = $('#panel'), veil = $('#veil');
veil.onclick = () => closePanel();
function closePanel(silent) {
 if (!panel.classList.contains('on')) return;
 panel.classList.remove('on'); veil.classList.remove('on'); panel.setAttribute('aria-hidden', 'true'); S.fiche = null;
 document.body.style.overflow = '';
 if (!silent && history.state && history.state.fiche) history.back();
}
window.addEventListener('popstate', () => { if (panel.classList.contains('on') && !(history.state && history.state.fiche)) closePanel(true); });
function showPanel(html) {
 panel.innerHTML = `<button class="close" title="Fermer (Échap)">${ic('x')}</button>` + html;
 $('.close', panel).onclick = () => closePanel();
 if (!panel.classList.contains('on')) { panel.classList.add('on'); veil.classList.add('on'); panel.setAttribute('aria-hidden', 'false'); history.pushState({fiche: 1}, ''); }
 document.body.style.overflow = 'hidden'; panel.scrollTop = 0;
}
async function openFiche(id, x) {
 closeDrop(); x = x || REG[id] || {};
 S.fiche = {id, d: null};
 showPanel(`<div class="fh" style="background-image:url('${x.bd ? img(x.bd, 1280, 720, 'w') : ''}')"><div class="in"><h2>${esc(x.t || '')}</h2><div class="meta"><span>Chargement de la fiche…</span></div></div></div><div class="fb"></div>`);
 const d = await api('cat/t/' + id + '.json');
 if (!S.fiche || S.fiche.id !== id) return;
 if (d.err) { $('.fb', panel).innerHTML = `<div class="empty">${ic('alert')}<b>Fiche indisponible</b>${esc(d.err)}</div>`; return; }
 S.fiche.d = d; REG[id] = Object.assign(REG[id] || {}, {id, t: d.t, y: d.y, img: d.img, bd: d.bd, g: d.g, n: d.n});
 drawFiche();
}
function metaOf(d) {
 const M = [];
 if (d.n) M.push(`<span class="st">★ ${note(d.n)}</span>`);
 M.push(`<span>${d.ty === 't' ? 'Série' : 'Film'}</span>`); if (d.y) M.push(`<span>${d.y}</span>`); if (d.dur) M.push(`<span>${esc(d.dur)}</span>`);
 if (d.ns) M.push(`<span>${d.ns} saison${d.ns > 1 ? 's' : ''}</span>`); if (d.st) M.push(`<span>${esc(d.st)}</span>`);
 if (d.cert) M.push(`<span><span class="bd">${/^\d+$/.test(d.cert) ? '-' + d.cert : esc(d.cert)}</span></span>`);
 return M.join('');
}
function drawFiche() {
 const d = S.fiche.d, W = d.where || {};
 const h = `<div class="fh" style="background-image:url('${d.bd ? img(d.bd.replace('/w1280/', '/original/'), 1600, 900, 'w') : ''}')"><div class="in">
  ${d.logo ? `<img class="logo" alt="${esc(d.t)}" src="${logo(d.logo)}">` : `<h2>${esc(d.t)}</h2>`}<div class="meta">${metaOf(d)}</div></div></div>
  <div class="fb"><div class="bts" id="f-bts"></div>
  <div class="cols"><div>${d.tag ? `<p class="tag">${esc(d.tag)}</p>` : ''}<p class="d">${esc(d.d || 'Pas encore de résumé en français.')}</p></div>
   <dl class="kv">${(d.gl || []).length ? `<dt>Genres</dt><dd>${esc(d.gl.join(', '))}</dd>` : ''}${d.dir ? `<dt>${d.ty === 't' ? 'Création' : 'Réalisation'}</dt><dd>${esc(d.dir)}</dd>` : ''}
   ${(d.cast || []).length ? `<dt>Avec</dt><dd>${esc(d.cast.slice(0, 4).map(c => c.n).join(', '))}</dd>` : ''}${d.to ? `<dt>Titre original</dt><dd>${esc(d.to)}</dd>` : ''}
   ${d.date ? `<dt>Sortie</dt><dd>${fdate(d.date)}</dd>` : ''}${d.next ? `<dt>Prochain épisode</dt><dd>S${d.next.s} É${d.next.e} · ${fdate(d.next.d)}</dd>` : ''}</dl></div>
  <div class="sec"><h3>Où le regarder <button class="lnk" id="f-abos">Mes abonnements ${ic('right')}</button></h3><div id="f-where">${whereHtml(d)}</div></div>
  ${d.ty === 'm' ? `<div class="sec"><h3>Ma vidéothèque <small>films sur la télé sans abonnement</small></h3><div id="f-lib"></div></div>` : ''}
  ${(d.seasons || []).length ? `<div class="sec"><h3>Épisodes</h3><div class="chips seas" id="f-seas">${d.seasons.map(s => `<button data-n="${s.n}">${esc(s.t)}</button>`).join('')}</div><div class="eps" id="f-eps"></div></div>` : ''}
  ${(d.cast || []).length ? `<div class="sec"><h3>Distribution</h3><div class="cast">${d.cast.map(c => `<div>${c.img ? `<img loading="lazy" src="${esc(img(c.img, 184, 184))}" alt="">` : '<i></i>'}${esc(c.n)}<small>${esc(c.r)}</small></div>`).join('')}</div></div>` : ''}
  ${(d.sim || []).length ? `<div class="sec"><h3>Dans le même genre</h3><div class="sim">${d.sim.slice(0, 14).map(card).join('')}</div></div>` : ''}</div>`;
 showPanel(h); drawFicheButtons();
 $('#f-abos').onclick = () => { closePanel(true); go('reglages'); };
 $$('#f-where [data-free]').forEach(b => b.onclick = () => lire({id: d.id, src: 'free', k: +b.dataset.free}, d.t));
 $$('#f-where [data-jf]').forEach(b => b.onclick = () => lire({id: d.id, src: 'jf'}, d.t));
 if (d.ty === 'm') drawLibBox(d);
 const sb = $$('#f-seas button');
 sb.forEach(b => b.onclick = () => { sb.forEach(z => z.classList.toggle('on', z === b)); eps(d, +b.dataset.n); });
 if (sb.length) { let t = sb[sb.length - 1]; if (d.last) sb.forEach(b => { if (+b.dataset.n === d.last.s) t = b; }); if (W.jf) t = sb[0]; t.click(); }
 $$('#panel img[loading]').forEach(i => i.addEventListener('error', () => i.remove(), {once: true}));
 wireStrips(panel);
}
function libDel(d) {
 const W = d.where || {}; if (!W.jf) return;
 modal(`<div class="mbox"><button class="mx" data-close>${ic('x')}</button><h2>Supprimer « ${esc(d.t)} » ?</h2>
  <p>${d.ty === 't' ? 'Tous les épisodes sont effacés' : 'Le fichier est effacé'} de ce PC et ${d.ty === 't' ? 'la série disparaît' : 'le film disparaît'} de la télé. Il ne sera pas retéléchargé tout seul.</p>
  <div style="display:flex;justify-content:flex-end;gap:10px;margin-top:16px"><button class="btn" data-close>Annuler</button><button class="btn big" id="ld-go" style="background:#e5484d;color:#fff">${ic('trash')}Supprimer</button></div></div>`);
 $('#ld-go').onclick = async () => {
  const b = $('#ld-go'); b.disabled = true; b.textContent = 'Suppression…';
  let r;
  try { r = await (await fetch('/api/lib/supprimer', {method: 'POST', headers: {'X-SavTV': '1', 'Content-Type': 'application/json'}, body: JSON.stringify({jid: W.jf.jid, id: d.id, ty: d.ty})})).json(); }
  catch (e) { r = {err: "L'appli ne répond plus"}; }
  if (!r || !r.ok) { b.disabled = false; b.innerHTML = ic('trash') + 'Supprimer'; toast((r && r.err) || 'Suppression impossible', 'err'); return; }
  closeModal(); toast(`« ${esc(d.t)} » supprimé de la vidéothèque`, 'ok');
  W.jf = null; drawFicheButtons(); const lb = $('#f-lib'); if (lb) drawLibBox(d);
  if ($('#lb-sub')) drawLib();
 };
}
function drawFicheButtons() {
 const d = S.fiche && S.fiche.d; if (!d) return;
 const W = d.where || {}, inl = !!S.LI[d.id], free = W.free || [], B = [];
 if (W.jf) B.push(`<button class="btn big p" data-a="play">${ic('play')}${d.ty === 't' ? 'Ouvrir sur la télé' : (W.jf.pct > 2 && W.jf.pct < 95 ? 'Reprendre sur la télé' : 'Lire sur la télé')}</button>`);
 else if (free.length) B.push(`<button class="btn big p" data-a="free">${ic('play')}Lire sur la télé · ${esc(free[0].n)}</button>`);
 B.push(`<button class="btn big ${inl ? 'g' : (W.jf || free.length ? '' : 'a')}" data-a="liste" title="${inl ? 'Retirer de Ma liste' : 'Ajoute ce titre à « Ma liste » sur la télé'}">${ic(inl ? 'check' : 'plus')}${inl ? 'Sur la télé · Ma liste' : 'Mettre sur la télé'}</button>`);
 if (d.trailer) B.push(`<button class="btn big" data-a="ba">${ic('clap')}Bande-annonce</button>`);
 if (d.ty === 'm' && !W.jf) B.push(`<button class="btn big" data-a="add">${ic('up')}J'ai ce film</button>`);
 if (W.jf && W.jf.jid) B.push(`<button class="btn big" data-a="del" title="Efface le fichier du PC et le retire de la télé">${ic('trash')}Supprimer de la vidéothèque</button>`);
 const dlSt = W.dl; const dlLabel = dlSt === 'ok' ? `${ic('check')}Dans Ma vidéothèque` : dlSt === 'dl' ? `${ic('clock')}Téléchargement en cours…` : `${ic('dl')}Télécharger gratuitement`; B.push(`<button class="btn big${dlSt === 'ok' ? ' g' : ''}" data-a="dlsav" ${dlSt === 'ok' || dlSt === 'dl' ? 'disabled' : ''}>${dlLabel}</button>`);
 const e = $('#f-bts'); if (!e) return; e.innerHTML = B.join('');
 const on = (a, f) => { const b = $(`[data-a=${a}]`, e); if (b) b.onclick = f; };
 on('play', () => lire({id: d.id, src: 'jf'}, d.t)); on('free', () => lire({id: d.id, src: 'free', k: 0}, d.t));
 on('liste', () => toggleListe(d.id, d.t)); on('ba', () => trailer(d)); on('add', () => pickFile(d)); on('dlsav', () => dlAdd(d)); on('del', () => libDel(d));
}
function whereHtml(d) {
 const W = d.where || {}, out = [], sav = [], mine = [], subs = [], rb = {};
 if (W.jf) sav.push(`<div class="wc sav"><div class="lo">${ic('lib')}</div><div><b>Ma vidéothèque</b><small>${W.jf.pct > 2 && W.jf.pct < 95 ? 'Commencé · ' + W.jf.pct + ' %' : 'Lecture immédiate sur la télé'}</small></div><button class="btn sm go" data-jf="1">${ic('play')}Lire</button></div>`);
 (W.free || []).forEach((f, i) => sav.push(`<div class="wc sav"><div class="lo">${ic('gift')}</div><div><b>${esc(f.n)}</b><small>Gratuit dans Sav TV${f.k === 'replay' ? ' · replay' : ''}</small></div><button class="btn sm go" data-free="${i}">${ic('play')}Lire</button></div>`));
 (W.subs || []).forEach(p => (p.mine ? mine : subs).push(`<div class="wc${p.mine ? ' mine' : ''}"><div class="lo">${p.logo ? `<img src="${esc(img(p.logo, 88, 88))}" alt="">` : ic('tv')}</div><div><b>${esc(p.n)}</b><small>${p.mine ? 'Inclus dans ton abonnement' : esc(p.typ)}${p.sav ? ' · aussi dans Sav TV' : ''}</small></div></div>`));
 (W.rent || []).concat(W.buy || []).forEach(p => { (rb[p.n] = rb[p.n] || {p, t: []}).t.push(p.typ); });
 if (sav.length) out.push('<div class="wsub">Sur Sav TV</div><div class="wg">' + sav.join('') + '</div>');
 if (mine.length) out.push('<div class="wsub">Avec tes abonnements</div><div class="wg">' + mine.join('') + '</div>');
 if (subs.length) out.push(`<div class="wsub">${mine.length ? 'Autres plateformes' : 'Sur les plateformes'}</div><div class="wg">` + subs.join('') + '</div>');
 const R = Object.values(rb).slice(0, 6);
 if (R.length) out.push('<div class="wsub">Location ou achat</div><div class="wg">' + R.map(z => `<div class="wc"><div class="lo">${z.p.logo ? `<img src="${esc(img(z.p.logo, 88, 88))}" alt="">` : ic('ticket')}</div><div><b>${esc(z.p.n)}</b><small>${esc([...new Set(z.t)].join(' ou '))}</small></div></div>`).join('') + '</div>');
 if (W.cine) out.push(`<div class="wsub">Au cinéma</div><div class="wg"><div class="wc"><div class="lo">${ic('ticket')}</div><div><b>${W.cine === 'futur' ? 'Bientôt au cinéma' : 'En salle en ce moment'}</b><small>${W.cine === 'futur' ? 'Sortie le ' + fdate(W.sortie) : 'Pas encore en streaming'}</small></div></div></div>`);
 if (!out.length) out.push(`<div class="note"><b>Pas encore disponible en France.</b> Mets-le sur la télé (Ma liste) : la fiche dira où le regarder dès qu'il arrive.</div>`);
 return out.join('');
}
async function drawLibBox(d) {
 const box = $('#f-lib'); if (!box) return; const W = d.where || {};
 if (W.jf) { box.innerHTML = `<div class="note"><b>Dans ta vidéothèque.</b> Il est sur la télé, rangée « Ma vidéothèque » — ou clique sur <b>Lire sur la télé</b>.</div><div id="f-dlp"></div>`; drawDlJob(d.id); return; }
 box.innerHTML = `<div class="mini-drop" id="f-drop">${ic('up')}<div><b>Tu as ce film sur ton PC ?</b>Glisse le fichier ici : il est copié dans la vidéothèque sous le nom « ${esc(d.t)}${d.y ? ' (' + d.y + ')' : ''} », avec son affiche sur la télé.</div><button class="btn" id="f-pick">Parcourir…</button></div>
  <div data-jobof="${esc(d.id)}"></div><div class="wsub" style="margin-top:18px">Télécharger gratuitement</div><div id="f-dlp"></div><div id="f-dl"></div>`;
 $('#f-pick').onclick = () => pickFile(d);
 dropZone($('#f-drop'), f => openAdd(f, d));
 S.dlsearch = d.id; pollJobs();
 if (!dlJobOf(d.id)) dlCard({etape: 'Recherche des sources…', st: 0, ind: 1, sub: 'Arte, france.tv, YouTube (gratuit officiel), Internet Archive (domaine public)'});
 else drawDlJob(d.id);
 const t0 = Date.now(), tick = setInterval(() => { const e = $('#f-dlp .dlsub'); if (!e || dlJobOf(d.id)) { clearInterval(tick); return; } e.textContent = 'Arte, france.tv, YouTube, Internet Archive · ' + Math.round((Date.now() - t0) / 1000) + ' s'; }, 1000);
 const r = await api('api/dl/sources', {id: d.id}); clearInterval(tick); if (S.dlsearch === d.id) S.dlsearch = '';
 if (!S.fiche || S.fiche.id !== d.id || !$('#f-dl')) return;
 const L = r.L || [];
 const LO = {arte: ['#fa481c', '#fff', 'arte'], francetv: ['#1d2d6b', '#fff', 'f.tv'], youtube: ['#ff0033', '#fff', 'YT'], archive: ['#e8e4d8', '#111', 'IA']};
 if (!dlJobOf(d.id)) $('#f-dlp').innerHTML = '';
 $('#f-dl').innerHTML = r.err ? `<div class="note err">${esc(r.err)}</div>` : L.length ?
  `<div class="dls">${L.map(s => `<div class="dl"><div class="lo" style="background:${LO[s.src][0]};color:${LO[s.src][1]}">${LO[s.src][2]}</div><div><b>${esc(s.n)}</b><small>${esc(s.note || '')}${s.q ? ' · ' + esc(s.q) : ''}${s.size ? ' · ' + size(s.size) : ''}</small></div>
   <button class="btn sm" data-i="${s.i}">${ic('dl')}Télécharger</button></div>`).join('')}</div>` :
  `<div class="note">Aucune source gratuite officielle pour ce film en ce moment (Arte, france.tv, YouTube, domaine public).</div>`;
 $$('#f-dl [data-i]').forEach(b => b.onclick = () => dlGo(d, +b.dataset.i));
 dlLock(d.id);
}
/* suivi d'un téléchargement dans la fiche : étapes en clair, reprise à la réouverture */
const STEPS = ['Recherche', 'Préparation', 'Téléchargement', 'Ajout à la vidéothèque', 'Prêt sur la télé'];
const STEP_OF = {prep: 1, attente: 1, telechargement: 2, assemblage: 3, copie: 3, scan: 3, ok: 4};
function dlJobOf(id) { return S.jobs.find(j => j.kind === 'dl' && j.id === id && (!j.fin || (Date.now() / 1000 - j.fin < 600 && j.etat !== 'annule'))); }
function dlLock(id) { const run = S.jobs.some(j => j.kind === 'dl' && j.id === id && !j.fin); $$('#f-dl [data-i]').forEach(b => b.disabled = run); }
function dlCard(c) {
 const e = $('#f-dlp'); if (!e) return;
 const steps = STEPS.map((s, i) => `<span class="${i < c.st ? 'ok' : i === c.st ? (c.err ? 'err' : 'on') : ''}">${i < c.st ? ic('check') : ''}${s}</span>`).join('');
 e.innerHTML = `<div class="dlp${c.err ? ' err' : c.ok ? ' ok' : ''}"><div class="steps">${steps}</div><b class="dlet">${esc(c.etape)}</b>
  <div class="prog${c.ind ? ' ind' : ''}${c.ok ? ' ok' : ''}"><i style="width:${c.pct || 0}%"></i></div><div class="pinfo"><span class="dlsub">${esc(c.sub || '')}</span><span>${c.pcts || ''}</span></div>${c.bts ? `<div class="dlbts">${c.bts}</div>` : ''}</div>`;
}
function drawDlJob(id) {
 const j = dlJobOf(id), e = $('#f-dlp'); if (!e) return;
 if (!j) { if (!S.dlpend && S.dlsearch !== id && !$('.dlp.err', e)) e.innerHTML = ''; dlLock(id); return; }
 const st = j.etat === 'erreur' || j.etat === 'annule' ? (j.done ? 2 : 1) : j.etat === 'ok' ? 5 : STEP_OF[j.etat] ?? 1, run = !j.fin;
 const ind = run && (j.etat !== 'telechargement' || !j.total);
 const sub = j.etat === 'erreur' ? 'Source : ' + (j.src || '') : j.etat === 'ok' ? (j.msg || '') + (j.file ? ' · ' + j.file : '') : j.total ? `${size(j.done || 0)} / ${size(j.total)} · ${j.src || ''}${j.lisible ? ' · déjà regardable sur la télé' : ''}` : (j.src || '');
 const bts = run ? `<button class="btn sm" data-dlx="${j.job}">Annuler</button>` : j.etat === 'ok' ? `<button class="btn sm p" data-dlplay="1">${ic('play')}Lire sur la télé</button>` :
  `<button class="btn sm" data-dlretry="1">Réessayer</button>`;
 dlCard({etape: j.etape || ETAT[j.etat] || j.etat, st, ind, pct: j.etat === 'telechargement' ? j.pct : run ? 0 : 100, pcts: j.etat === 'telechargement' && j.total ? j.pct + ' %' : '',
  sub, ok: j.etat === 'ok', err: !run && j.etat !== 'ok', bts});
 const b1 = $('#f-dlp [data-dlx]'); if (b1) b1.onclick = () => api('api/jobs/annuler', {job: j.job}).then(pollJobs);
 const b2 = $('#f-dlp [data-dlplay]'); if (b2) b2.onclick = () => lire(j.jid ? {jid: j.jid} : {id: j.id, src: 'jf'}, j.t);
 const b3 = $('#f-dlp [data-dlretry]'); if (b3) b3.onclick = () => { S.jobs = S.jobs.filter(z => z !== j); $('#f-dlp').innerHTML = ''; dlLock(id); };
 dlLock(id);
}
async function dlGo(d, i) {
 S.dlpend = 1; $$('#f-dl [data-i]').forEach(b => b.disabled = true);
 dlCard({etape: 'Préparation', st: 1, ind: 1, sub: 'Connexion à la source…'});
 const x = await api('api/dl/start', {id: d.id, i}); S.dlpend = 0;
 if (x.err) { dlCard({etape: 'Impossible de lancer le téléchargement', st: 1, err: 1, sub: x.err, pct: 100}); toast(esc(x.err), 'err'); dlLock(d.id); return; }
 toast(`Téléchargement de « ${esc(d.t)} » lancé · suivi ici et sur la télé`, 'ok');
 S.jobs.unshift(x.job); jobsBadge(); drawDlJob(d.id); pollJobs();
}
async function eps(d, n) {
 const box = $('#f-eps'); if (!box) return; box.innerHTML = '<div class="note">Chargement des épisodes…</div>';
 const s = await api('cat/t/' + d.id + '/s' + n + '.json'); if (!S.fiche || S.fiche.id !== d.id) return;
 if (s.err) { box.innerHTML = `<div class="note err">${esc(s.err)}</div>`; return; }
 box.innerHTML = s.eps.map(e => `<div class="ep${e.fut ? ' fut' : ''}"><div class="im">${e.img ? `<img loading="lazy" src="${esc(img(e.img, 420, 236))}" alt="">` : ''}${e.jf && e.jf.pct ? `<div class="pg"><i style="width:${e.jf.pct}%"></i></div>` : ''}</div>
  <div class="tx"><b>${e.n}. ${esc(e.t)}</b><small>${[e.fut ? 'Sortie le ' + fdate(e.date) : fdate(e.date), e.min ? e.min + ' min' : ''].filter(Boolean).join(' · ')}${e.jf ? ' · <span style="color:#7cf0b0">dans ta vidéothèque</span>' : ''}</small><p>${esc(e.d || '')}${(e.d || '').length >= 300 ? '…' : ''}</p></div>
  ${e.jf ? `<button class="btn sm act" data-e="${e.n}">${ic('play')}Lire sur la télé</button>` : ''}</div>`).join('') || '<div class="note">Aucun épisode.</div>';
 $$('[data-e]', box).forEach(b => b.onclick = () => lire({id: d.id, src: 'jf', s: n, e: +b.dataset.e}, d.t + ' · S' + n + ' É' + b.dataset.e));
}
function openJf(x) {
 S.fiche = {id: x.id, d: null};
 showPanel(`<div class="fh" style="background-image:url('${x.bd ? img(x.bd, 1280, 720, 'w') : ''}')"><div class="in"><h2>${esc(x.t)}</h2><div class="meta"><span>${kind(x)}</span>${x.y ? `<span>${esc(x.y)}</span>` : ''}${x.g ? `<span>${esc(x.g)}</span>` : ''}</div></div></div>
  <div class="fb"><div class="bts"><button class="btn big p" id="j-play">${ic('play')}Lire sur la télé</button></div><p class="d">${esc(x.d || '')}</p><div class="note">Ce titre de la vidéothèque n'a pas de fiche dans le catalogue (Jellyfin ne l'a pas identifié).</div></div>`);
 $('#j-play').onclick = () => lire({jid: x.j}, x.t);
}
function openPluto(x) {
 S.fiche = {id: x.id, d: null};
 showPanel(`<div class="fh" style="background-image:url('${x.bd ? img(x.bd, 1280, 720, 'w') : ''}')"><div class="in"><h2>${esc(x.t)}</h2><div class="meta"><span>Gratuit · Pluto TV</span>${x.y ? `<span>${esc(x.y)}</span>` : ''}${x.g ? `<span>${esc(x.g)}</span>` : ''}</div></div></div>
  <div class="fb"><div class="bts"><button class="btn big p" id="p-play">${ic('play')}Lire sur la télé</button></div><p class="d">${esc(x.d || '')}</p></div>`);
 $('#p-play').onclick = () => lire({pluto: JSON.stringify(x.pl), t: x.t}, x.t);
}
function trailer(d) {
 const t = d.trailer; if (!t) return;
 modal(`<div class="mbox video"><button class="mx" data-close>${ic('x')}</button><iframe allow="autoplay; encrypted-media; fullscreen" allowfullscreen src="https://www.youtube-nocookie.com/embed/${encodeURIComponent(t.yt)}?autoplay=1&rel=0&hl=fr&cc_lang_pref=fr"></iframe></div>`);
}

/* ---------- télé : lire, appairer ---------- */
async function lire(q, title) {
 const r = await api('api/tv/lire', q);
 if (r.pair) { S.pend = {q, title}; return pairModal(); }
 if (r.err || !r.ok) { toast(esc(r.err || 'La télé n\'a pas reçu l\'ordre'), 'err', 6000); return; }
 const m = {lecture: `Lecture de « ${esc(title)} » lancée sur la télé`, fiche: `« ${esc(title)} » ouvert sur la télé`, recherche: `Sav TV cherche « ${esc(title)} » sur la télé`}[r.mode] || 'Envoyé à la télé';
 if (r.tv === false) toast(m + ' — mais la télé ne répond pas : allume-la et ouvre Sav TV', 'err', 7000); else toast(m + (r.src ? ' · ' + esc(r.src) : ''), 'ok', 5000);
}
function modal(html, onclose) {
 const m = $('#modal'); m.innerHTML = html; m.classList.add('on'); S.onclose = onclose || null;
 $$('[data-close]', m).forEach(b => b.onclick = closeModal);
}
function closeModal() { const m = $('#modal'); if (!m.classList.contains('on')) return; m.classList.remove('on'); m.innerHTML = ''; const f = S.onclose; S.onclose = null; if (f) f(); }
$('#modal').addEventListener('mousedown', e => { if (e.target.id === 'modal' && !S.up) closeModal(); });
async function pairModal() { return choisirTele(); }
async function pairModalCode() {
 const e = S.etat && S.etat.tv || {};
 if (e.paired) {
  modal(`<div class="mbox"><button class="mx" data-close>${ic('x')}</button><h2>Télé associée</h2><p>Ce PC envoie les films à la télé « Sav TV ».</p>
   <div class="note">${e.ecoute ? '<b style="color:#7cf0b0">La télé écoute.</b> « Lire sur la télé » lance la lecture tout de suite.' : '<b>La télé ne répond pas.</b> Allume-la et ouvre Sav TV : les ordres passeront dès qu\'elle écoute.'}</div>
   <div class="bts" style="display:flex;gap:10px;margin-top:20px"><button class="btn" id="tv-forget">${ic('trash')}Dissocier ce PC</button><span style="flex:1"></span><button class="btn p" data-close>OK</button></div></div>`);
  $('#tv-forget').onclick = async () => { await api('api/tv/oublier'); toast('Ce PC est dissocié de la télé', 'ok'); closeModal(); etat(); };
  return;
 }
 modal(`<div class="mbox"><button class="mx" data-close>${ic('x')}</button><h2>Associer la télé</h2><p>Une seule fois : ensuite, « Lire sur la télé » lance le film directement.</p>
  <ol class="steps"><li><span>Allume la télé et ouvre <b>Sav TV</b>.</span></li><li><span>Clique sur <b>Afficher le code</b> : un code à 4 chiffres apparaît sur la télé.</span></li><li><span>Tape ce code ci-dessous.</span></li></ol>
  <button class="btn a" id="tv-ask">${ic('tv')}Afficher le code sur la télé</button><div id="tv-msg" class="note hide" style="margin-top:12px"></div>
  <div class="code"><input id="tv-code" inputmode="numeric" maxlength="4" placeholder="····" autocomplete="off"><button class="btn p big" id="tv-ok">Associer</button></div></div>`);
 const msg = t => { const m = $('#tv-msg'); m.innerHTML = t; m.classList.remove('hide'); };
 $('#tv-ask').onclick = async () => { const r = await api('api/tv/demande'); msg(r.ok ? 'Le code est affiché sur la télé (valable 3 minutes).' : '<span class="err">' + esc(r.err || 'La télé ne répond pas') + '</span>'); $('#tv-code').focus(); };
 const ok = async () => {
  const c = $('#tv-code').value.trim(); if (!/^\d{4}$/.test(c)) { msg('<span class="err">Le code a 4 chiffres.</span>'); return; }
  const r = await api('api/tv/appairer', {code: c});
  if (!r.ok) { msg('<span class="err">' + esc(r.err || 'Code refusé') + (r.reste != null ? ' (' + r.reste + ' essais restants)' : '') + '</span>'); return; }
  closeModal(); toast('Télé associée', 'ok'); await etat();
  if (S.pend) { const p = S.pend; S.pend = null; lire(p.q, p.title); }
 };
 $('#tv-ok').onclick = ok; $('#tv-code').addEventListener('keydown', e => { if (e.key === 'Enter') ok(); });
}
async function etat() {
 const r = await api('api/etat'); if (r.err) { $('#tvchip').className = 'tvchip off'; $('#tvchip span').textContent = 'Appli hors ligne'; return; }
 S.etat = r; const t = r.tv || {}, c = $('#tvchip');
 c.className = 'tvchip ' + (t.paired ? (t.ecoute ? 'ok' : 'off') : 'no');
 $('span', c).textContent = t.paired ? (t.cible ? (t.nom || 'Télé choisie') + (t.ecoute ? '' : ' · éteinte') : (t.ecoute ? 'Télé prête' : 'Télé éteinte')) : 'Choisir la télé';
 c.title = t.paired ? (t.ecoute ? 'La télé écoute : « Lire sur la télé » marche tout de suite' : 'Allume la télé et ouvre Sav TV') : 'Associer ce PC à la télé (code à 4 chiffres)';
 if (r.jobs && !S.jobs.some(j => !j.fin)) pollJobs();
}
$('#tvchip').onclick = pairModal;

/* ---------- ajouter un film que j'ai ---------- */
const VEXT = /\.(mp4|mkv|avi|mov|m4v|wmv|ts|m2ts|webm|mpe?g|flv|ogv)$/i;
function pickFile(d) { const i = $('#file-in'); i.value = ''; i.onchange = () => { if (i.files[0]) openAdd(i.files[0], d); }; i.click(); }
function dropZone(el, cb) {
 el.addEventListener('dragover', e => { e.preventDefault(); e.stopPropagation(); el.classList.add('hov'); });
 el.addEventListener('dragleave', () => el.classList.remove('hov'));
 el.addEventListener('drop', e => { e.preventDefault(); e.stopPropagation(); el.classList.remove('hov'); hideDropAll(); const f = e.dataTransfer.files[0]; if (f) cb(f); });
}
let dragN = 0;
const hideDropAll = () => { dragN = 0; $('#dropall').classList.remove('on'); };
window.addEventListener('dragenter', e => { if ([...(e.dataTransfer?.types || [])].includes('Files')) { dragN++; $('#dropall').classList.add('on'); } });
window.addEventListener('dragleave', () => { if (--dragN <= 0) hideDropAll(); });
window.addEventListener('dragover', e => e.preventDefault());
window.addEventListener('drop', e => { e.preventDefault(); hideDropAll(); if (S.up) return; const f = e.dataTransfer?.files?.[0]; if (f) openAdd(f, S.fiche && S.fiche.d && S.fiche.d.ty === 'm' ? S.fiche.d : null); });
function guess(name) {
 let s = name.replace(/\.[^.]+$/, '').replace(/[._]+/g, ' ').replace(/\[[^\]]*\]/g, ' ');
 const m = s.match(/^(.*?)[\s(]*((?:19|20)\d{2})(?!\d)/); let y = '';
 if (m && m[1].trim().length > 1) { s = m[1]; y = m[2]; }
 s = s.replace(/\b(1080p|720p|2160p|4k|uhd|bluray|blu ray|brrip|bdrip|webrip|web dl|webdl|web|hdtv|dvdrip|x264|x265|h264|h265|hevc|aac|ac3|dts|multi|truefrench|french|vff|vfq|vostfr|subfrench|proper|repack|hdr|10bit)\b.*$/i, '');
 return {q: s.replace(/[()-]+$/, '').replace(/\s+/g, ' ').trim(), y};
}
function openAdd(file, d) {
 if (!VEXT.test(file.name)) { toast(`« ${esc(file.name)} » n'est pas une vidéo (mp4, mkv, avi…)`, 'err'); return; }
 if (S.up) { toast('Une copie est déjà en cours', 'err'); return; }
 const g = guess(file.name), A = {file, id: d ? d.id : null, d};
 const head = `<button class="mx" data-close>${ic('x')}</button><h2>Ajouter à ma vidéothèque</h2><p>Le fichier est copié dans le dossier de Jellyfin, renommé d'après la fiche ; le film arrive sur la télé avec son affiche.</p>
  <div class="filebar">${ic('film')}<div><b>${esc(file.name)}</b><small>${size(file.size)}</small></div></div>`;
 if (d) return confirmAdd(A, head);
 modal(`<div class="mbox wide">${head}<div class="qin"><input id="ad-q" value="${esc(g.q)}" placeholder="Titre du film"><button class="btn" id="ad-s">${ic('search')}Chercher</button></div>
  <div style="color:var(--mut);font-size:13.5px">Choisis la bonne fiche :</div><div class="picks" id="ad-picks"><div class="note">Recherche…</div></div>
  <div style="display:flex;justify-content:flex-end;gap:10px;margin-top:16px"><button class="btn" data-close>Annuler</button><button class="btn a" id="ad-next" disabled>Continuer</button></div></div>`);
 const look = async () => {
  const q = $('#ad-q').value.trim(); if (!q) return; $('#ad-picks').innerHTML = '<div class="note">Recherche…</div>';
  const r = await api('cat/search.json', {q}); if (!$('#ad-picks')) return;
  let L = (r.res || []).filter(x => x.id[0] === 'm');
  if (g.y) L = L.filter(x => x.y === g.y).concat(L.filter(x => x.y !== g.y));
  L.forEach(x => REG[x.id] = x);
  $('#ad-picks').innerHTML = L.length ? L.slice(0, 18).map(x => `<div class="pick" data-id="${x.id}">${x.img ? `<img src="${esc(img(x.img, 240, 360))}" alt="">` : '<div class="ph"></div>'}<b>${esc(x.t)}</b><small>${x.y || ''}</small></div>`).join('') : `<div class="note">${esc(r.err || 'Aucun film trouvé : essaie un autre titre.')}</div>`;
  $$('#ad-picks .pick').forEach(p => p.onclick = () => { $$('#ad-picks .pick').forEach(z => z.classList.toggle('on', z === p)); A.id = p.dataset.id; $('#ad-next').disabled = false; });
  const first = $('#ad-picks .pick'); if (first && g.y && REG[first.dataset.id].y === g.y) first.click();
 };
 $('#ad-s').onclick = look; $('#ad-q').addEventListener('keydown', e => { if (e.key === 'Enter') look(); });
 $('#ad-next').onclick = () => { A.d = REG[A.id]; confirmAdd(A, head); };
 look();
}
async function confirmAdd(A, head) {
 const x = A.d || REG[A.id] || {};
 modal(`<div class="mbox">${head}<div class="done">${x.img ? `<img src="${esc(img(x.img, 220, 330))}" alt="">` : ''}<div><b>${esc(x.t)}${x.y ? ' (' + esc(x.y) + ')' : ''}</b><div id="ad-dest" class="dest">Vérification…</div></div></div>
  <div id="ad-run"></div><div style="display:flex;justify-content:flex-end;gap:10px;margin-top:16px" id="ad-bts"><button class="btn" data-close>Annuler</button><button class="btn a big" id="ad-go" disabled>${ic('up')}Copier dans la vidéothèque</button></div></div>`);
 const v = await api('api/import/verifier', {id: A.id, name: A.file.name, size: A.file.size});
 if (!$('#ad-dest')) return;
 if (!v.ok) { $('#ad-dest').innerHTML = `<span class="err">${esc(v.err)}</span>`; return; }
 $('#ad-dest').innerHTML = `Sera copié en <b>${esc(v.nom)}</b><br>dans ${esc(v.lib)}`;
 $('#ad-go').disabled = false; $('#ad-go').onclick = () => upload(A);
}
function upload(A) {
 const x = A.d || REG[A.id] || {}, t0 = Date.now();
 $('#ad-bts').innerHTML = `<button class="btn" id="ad-cancel">Annuler la copie</button>`;
 $('#ad-run').innerHTML = `<div class="prog" id="ad-p"><i></i></div><div class="pinfo"><span id="ad-i">Copie…</span><span id="ad-pc">0 %</span></div>`;
 const xhr = new XMLHttpRequest(); S.up = {xhr, id: A.id};
 xhr.open('POST', '/api/import?' + new URLSearchParams({id: A.id, name: A.file.name}));
 xhr.setRequestHeader('X-SavTV', '1');
 xhr.upload.onprogress = e => {
  if (!e.lengthComputable || !$('#ad-p')) return; const p = Math.floor(e.loaded * 100 / e.total), s = (Date.now() - t0) / 1000, v = e.loaded / Math.max(s, .1), rest = (e.total - e.loaded) / Math.max(v, 1);
  $('#ad-p i').style.width = p + '%'; $('#ad-pc').textContent = p + ' %';
  $('#ad-i').textContent = `${size(e.loaded)} / ${size(e.total)} · ${size(v)}/s` + (rest > 3 ? ` · encore ${rest > 90 ? Math.round(rest / 60) + ' min' : Math.round(rest) + ' s'}` : '');
 };
 xhr.onload = () => {
  let r = {}; try { r = JSON.parse(xhr.responseText); } catch (e) {}
  if (!r.ok) { S.up = null; fail(r.err || 'copie refusée (' + xhr.status + ')'); return; }
  S.jobs.unshift(r.job); jobsBadge(); waitJob(r.job.job, x);
 };
 xhr.onerror = () => { S.up = null; fail('copie interrompue'); };
 xhr.onabort = () => { S.up = null; if ($('#ad-run')) { $('#ad-run').innerHTML = '<div class="note">Copie annulée : rien n\'a été ajouté.</div>'; $('#ad-bts').innerHTML = '<button class="btn" data-close>Fermer</button>'; $$('#modal [data-close]').forEach(b => b.onclick = closeModal); } };
 $('#ad-cancel').onclick = () => xhr.abort();
 xhr.send(A.file);
 function fail(t) { if (!$('#ad-run')) { toast(t, 'err'); return; } $('#ad-run').innerHTML = `<div class="note err">${esc(t)}</div>`; $('#ad-bts').innerHTML = '<button class="btn" data-close>Fermer</button>'; $$('#modal [data-close]').forEach(b => b.onclick = closeModal); }
}
async function waitJob(jid, x) {
 if ($('#ad-i')) { $('#ad-p').className = 'prog ind'; $('#ad-i').textContent = 'Jellyfin ajoute le film à la vidéothèque…'; $('#ad-pc').textContent = ''; $('#ad-bts').innerHTML = '<button class="btn" data-close>Continuer en arrière-plan</button>'; $$('#modal [data-close]').forEach(b => b.onclick = closeModal); }
 for (let i = 0; i < 400; i++) {
  await new Promise(r => setTimeout(r, 1500));
  const r = await api('api/jobs'); const j = (r.L || []).find(z => z.job === jid); if (!j) continue;
  if (!j.fin) continue;
  S.up = null; S.home = {}; S.JF.add(j.id); pollJobs();
  if (!$('#ad-run')) return;
  if (j.etat !== 'ok') { $('#ad-run').innerHTML = `<div class="note err">${esc(j.msg)}</div>`; return; }
  $('#ad-run').innerHTML = `<div class="prog ok"><i style="width:100%"></i></div><div class="done" style="margin-top:14px">${j.img ? `<img src="${esc(img(j.img, 220, 330))}" alt="">` : ''}<div><b>« ${esc(x.t || j.t)} » est dans ta vidéothèque</b><span style="color:var(--mut)">${esc(j.msg)}</span><br><small style="color:var(--mut2)">${esc(j.file || '')}</small></div></div>`;
  $('#ad-bts').innerHTML = `<button class="btn" data-close>Fermer</button><button class="btn" id="ad-f">Voir la fiche</button><button class="btn p" id="ad-play">${ic('play')}Lire sur la télé</button>`;
  $$('#modal [data-close]').forEach(b => b.onclick = closeModal);
  $('#ad-f').onclick = () => { closeModal(); openFiche(j.id); };
  $('#ad-play').onclick = () => { closeModal(); lire(j.jid ? {jid: j.jid} : {id: j.id, src: 'jf'}, x.t || j.t); };
  if (S.fiche && S.fiche.id === j.id) openFiche(j.id);
  return;
 }
}
$('#add-btn').onclick = () => {
 const d = S.fiche && S.fiche.d && S.fiche.d.ty === 'm' && !(S.fiche.d.where || {}).jf ? S.fiche.d : null;
 modal(`<div class="mbox"><button class="mx" data-close>${ic('x')}</button><h2>Ajouter un film que j'ai</h2><p>Choisis un fichier vidéo de ce PC : il est copié dans ta vidéothèque Jellyfin et apparaît sur la télé avec son affiche.</p>
  <div class="bigdrop" id="ad-big">${ic('up')}<b>Glisse le fichier ici</b><small>ou clique pour parcourir · mp4, mkv, avi, mov…</small></div></div>`);
 $('#ad-big').onclick = () => pickFile(d); dropZone($('#ad-big'), f => openAdd(f, d));
};

/* ---------- réglages ---------- */
async function drawSettings() {
 const m = $('#main'), e = S.etat || {};
 m.innerHTML = `<div class="page"><div class="ph1"><h1>Réglages</h1></div><div class="set">
  <div class="box"><h3>Serveur Sav TV</h3><p>Installer Sav TV sur une télé, dossiers de vidéos, comptes Twitch et YouTube, mises à jour, diagnostic.</p><div class="libline"><span style="flex:1"></span><button class="btn" id="st-admin">${ic('ext')}Ouvrir les réglages du serveur</button></div></div>
  <div class="box"><h3>Télé</h3><p>Pour lancer un film sur la télé depuis ce PC.</p><div class="libline"><div id="st-tv" class="note" style="flex:1"></div><button class="btn" id="st-pair">${ic('tv')}Gérer</button></div></div>
  <div class="box"><h3>Abonnements du foyer</h3><p>Coche ceux que vous avez : les fiches les mettent en avant (« Inclus dans ton abonnement »), sur ce PC et sur la télé.</p><div class="abos" id="st-abos"><div class="note">Chargement…</div></div></div>
  <div class="box"><h3>Vidéothèque</h3><p>Les films ajoutés ou téléchargés sont copiés ici, puis Jellyfin les montre à la télé.</p><div id="st-lib" class="note"></div></div>
  <div class="box"><h3>À propos</h3><p style="margin:0;color:var(--mut)">Sav TV — Films & séries ${esc(e.v || '')} · catalogue TMDB en français · Ma liste : ${esc(e.data || '')}\\catalogue.json</p></div></div></div>`;
 const t = e.tv || {};
 $('#st-tv').innerHTML = t.paired ? (t.ecoute ? '<b style="color:#7cf0b0">Associée · la télé écoute.</b>' : '<b>Associée</b> · la télé est éteinte ou Sav TV est fermé.') : '<b>Pas encore associée.</b> Il faut le code à 4 chiffres affiché par la télé.';
 $('#st-pair').onclick = pairModal;
 $('#st-admin').onclick = async () => { const r = await api('api/admin'); toast(r.ok ? 'Réglages du serveur ouverts' : esc(r.err || 'Impossible'), r.ok ? 'ok' : 'err'); };
 const j = e.jf || {}, l = j.lib;
 $('#st-lib').innerHTML = l ? `<b>${esc(l.n)}</b> · ${esc(l.path)} ${l.ok ? `· ${size(l.free)} libres` : '<span class="err">· dossier introuvable</span>'} · ${j.n} titres dans Jellyfin` : `<span class="err">${esc(j.err || 'Jellyfin introuvable')}</span>`;
 const r = await api('cat/abos.json'); if (S.page !== 'reglages') return;
 if (r.err) { $('#st-abos').innerHTML = `<div class="note err">${esc(r.err)}</div>`; return; }
 $('#st-abos').innerHTML = r.all.map(p => `<div class="ab${p.on ? ' on' : ''}" data-id="${p.id}">${p.logo ? `<img src="${esc(img(p.logo, 80, 80))}" alt="">` : ''}<span>${esc(p.n)}</span><span class="cb">${ic('check')}</span></div>`).join('');
 $$('#st-abos .ab').forEach(a => a.onclick = async () => {
  a.classList.toggle('on'); const ids = $$('#st-abos .ab.on').map(z => z.dataset.id);
  const x = await api('cat/abos', {set: ids.join(',')}); if (x.err) toast(x.err, 'err'); else toast('Abonnements enregistrés', 'ok', 1800);
 });
}
$('#set-btn').onclick = () => go('reglages');
$$('#tabs button').forEach(b => b.onclick = () => go(b.dataset.go));
$('#home-link').onclick = () => go('accueil');

/* ---------- clavier, défilement ---------- */
document.addEventListener('keydown', e => {
 if ((e.ctrlKey && (e.key === 'k' || e.key === 'f')) || (e.key === '/' && !/INPUT|TEXTAREA/.test(document.activeElement.tagName))) { e.preventDefault(); qi.focus(); qi.select(); return; }
 if (e.key === 'Escape') { if ($('#modal.on')) { if (!S.up) closeModal(); return; } if (panel.classList.contains('on')) { closePanel(); return; } }
});
window.addEventListener('scroll', () => $('#top').classList.toggle('scrolled', scrollY > 30), {passive: true});

/* ---------- démarrage ---------- */
api('cat/liste.json').then(r => setListe(r));
etat(); setInterval(etat, 20000);
render();


/* ---------- gestionnaire de téléchargements (façon launcher) ---------- */
P.pause = 'M8 5v14M16 5v14';
const DLM = (() => {
 const D = {items: [], open: false, more: false, busy: {}, els: {}, ask: null, t: 0};
 const st = document.createElement('style'); st.textContent = `
#dlb{position:fixed;left:0;right:0;bottom:0;z-index:900;height:62px;display:none;align-items:center;gap:18px;padding:0 24px;background:rgba(17,17,24,.97);border-top:1px solid rgba(255,255,255,.08);cursor:pointer;font-family:Inter,system-ui,sans-serif;transition:background .2s}
#dlb:hover{background:#1a1a24}#dlb.on{display:flex}#dlb .ring{width:38px;height:38px;flex:none}#dlb .ring circle{fill:none;stroke-width:4}
#dlb .tx{flex:1;min-width:0}#dlb .a{font-size:14px;font-weight:700;color:#fff;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}#dlb .b{font-size:12px;color:rgba(255,255,255,.5);margin-top:2px}
#dlb .go{height:36px;padding:0 18px;border-radius:18px;border:0;background:rgba(255,255,255,.1);color:#fff;font:700 13px Inter,system-ui;cursor:pointer}
#dlpill{position:fixed;right:20px;bottom:20px;z-index:900;height:44px;padding:0 18px;border-radius:22px;border:1px solid rgba(255,255,255,.12);background:#16161f;color:#fff;font:700 13px Inter,system-ui;display:flex;align-items:center;gap:8px;cursor:pointer;box-shadow:0 8px 24px rgba(0,0,0,.4);transition:transform .15s}
#dlpill:hover{transform:translateY(-2px)}#dlpill .ico{width:18px;height:18px}#dlpill.hid{display:none}
#dlbk{position:fixed;inset:0;z-index:950;background:rgba(0,0,0,.45);opacity:0;pointer-events:none;transition:opacity .25s}#dlbk.on{opacity:1;pointer-events:auto}
#dld{position:fixed;top:0;right:0;bottom:0;width:480px;max-width:100vw;z-index:960;background:#111118;border-left:1px solid rgba(255,255,255,.08);transform:translateX(102%);transition:transform .28s cubic-bezier(.2,.8,.2,1);display:flex;flex-direction:column;font-family:Inter,system-ui,sans-serif;color:#f2f2f5}
#dld.on{transform:none}#dld .hd{padding:22px 24px 14px;display:flex;align-items:center;gap:12px;border-bottom:1px solid rgba(255,255,255,.06)}
#dld .hd h3{font-size:20px;font-weight:800;flex:1;margin:0}#dld .hd small{display:block;font-size:12px;font-weight:600;color:rgba(255,255,255,.45);margin-top:3px}
#dld .ib{width:36px;height:36px;border-radius:18px;border:0;background:rgba(255,255,255,.08);color:#fff;display:flex;align-items:center;justify-content:center;cursor:pointer;transition:background .15s}
#dld .ib:hover{background:rgba(255,255,255,.18)}#dld .ib .ico{width:18px;height:18px}#dld .ib.red:hover{background:#c33b4f}
#dld .pa{height:34px;padding:0 14px;border-radius:17px;border:0;background:rgba(255,255,255,.08);color:#fff;font:700 12px Inter,system-ui;cursor:pointer}#dld .pa:hover{background:rgba(255,255,255,.16)}
#dld .ls{flex:1;overflow-y:auto;padding:8px 16px 24px}#dld .sec{font-size:11px;font-weight:800;letter-spacing:1.5px;text-transform:uppercase;color:rgba(255,255,255,.38);margin:18px 8px 10px}
.dli{display:flex;gap:14px;align-items:center;padding:12px;border-radius:14px;background:#181822;margin-bottom:10px;overflow:hidden;transition:opacity .25s,transform .25s,max-height .3s,margin .3s,padding .3s;max-height:140px}
.dli:hover{background:#1e1e2a}.dli.gone{opacity:0;transform:translateX(40px);max-height:0;margin:0;padding:0 12px}
.dli .po{width:52px;height:78px;border-radius:8px;flex:none;background:#24242f center/cover;display:flex;align-items:center;justify-content:center;color:rgba(255,255,255,.3)}.dli .po .ico{width:22px;height:22px}
.dli .bd{flex:1;min-width:0}.dli .tt{font-size:14px;font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.dli .sb{font-size:12px;color:rgba(255,255,255,.45);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;margin-top:2px;min-height:15px}
.dli .pb{height:6px;border-radius:3px;background:rgba(255,255,255,.1);margin:9px 0 6px;overflow:hidden}.dli .pb i{display:block;height:100%;border-radius:3px;background:#FF4F6E;transition:width 1.4s linear}
.dli.pause .pb i{background:#6b6b7a}.dli.done .pb i{background:#1a9e5a}.dli.err .pb i{background:#d9822b}.dli.queue .pb i{background:#8a7cff}
.dli .mt{display:flex;justify-content:space-between;font-size:11.5px;color:rgba(255,255,255,.5);font-variant-numeric:tabular-nums}
.dli .ac{display:flex;gap:8px;flex:none}.dli .cf{display:none;flex-direction:column;gap:8px;flex:1}.dli.ask .bd,.dli.ask .ac{display:none}.dli.ask .cf{display:flex}
.dli .cf b{font-size:13px}.dli .cf div{display:flex;gap:8px}.dli .cf button{height:32px;padding:0 14px;border-radius:16px;border:0;font:700 12px Inter,system-ui;cursor:pointer;color:#fff;background:rgba(255,255,255,.1)}.dli .cf .y{background:#c33b4f}
#dld .more{display:block;width:100%;height:38px;border-radius:12px;border:1px dashed rgba(255,255,255,.15);background:none;color:rgba(255,255,255,.6);font:600 13px Inter,system-ui;cursor:pointer}
#dld .emp{text-align:center;color:rgba(255,255,255,.35);font-size:14px;padding:60px 20px}
#dld .sec{display:flex;align-items:center;justify-content:space-between}#dld .sec button{border:0;background:none;color:rgba(255,255,255,.45);font:700 11px Inter,system-ui;letter-spacing:.5px;cursor:pointer;padding:4px 8px;border-radius:10px;text-transform:none}#dld .sec button:hover{background:rgba(195,59,79,.2);color:#ff8a9b}
#dlc{position:absolute;inset:0;background:rgba(10,10,14,.82);display:none;align-items:center;justify-content:center;padding:24px;z-index:5}#dlc.on{display:flex}#dlc .bx{background:#1c1c27;border-radius:18px;padding:24px;width:100%;box-shadow:0 20px 60px rgba(0,0,0,.6)}#dlc b{display:block;font-size:17px;margin-bottom:8px}#dlc p{font-size:13px;color:rgba(255,255,255,.6);line-height:1.5;margin:0 0 18px}#dlc .bt{display:flex;gap:10px}#dlc button{flex:1;height:42px;border-radius:21px;border:0;font:700 14px Inter,system-ui;cursor:pointer;color:#fff;background:rgba(255,255,255,.1)}#dlc .y{background:#c33b4f}`;
 document.head.append(st);
 const bar = document.createElement('div'); bar.id = 'dlb';
 bar.innerHTML = `<svg class="ring" viewBox="0 0 40 40"><circle cx="20" cy="20" r="16" stroke="rgba(255,255,255,.12)"/><circle class="rv" cx="20" cy="20" r="16" stroke="#FF4F6E" stroke-linecap="round" stroke-dasharray="100.5" stroke-dashoffset="100.5" transform="rotate(-90 20 20)" style="transition:stroke-dashoffset 1.4s linear"/></svg><div class="tx"><div class="a"></div><div class="b"></div></div><button class="go">Gérer</button>`;
 const pill = document.createElement('div'); pill.id = 'dlpill'; pill.innerHTML = ic('dl') + '<span>Téléchargements</span>';
 const bk = document.createElement('div'); bk.id = 'dlbk';
 const dr = document.createElement('div'); dr.id = 'dld';
 dr.innerHTML = `<div class="hd"><div style="flex:1"><h3>Téléchargements</h3><small class="sum"></small></div><button class="pa" data-all="pause">Tout mettre en pause</button><button class="pa" data-bulk="all">Tout supprimer</button><button class="ib" data-close title="Fermer">${ic('x')}</button></div><div class="ls"></div><div id="dlc"><div class="bx"><b></b><p></p><div class="bt"><button class="y" data-cf="yes">Supprimer</button><button data-cf="no">Annuler</button></div></div></div>`;
 document.body.append(bar, pill, bk, dr);
 const ls = $('.ls', dr);
 const gb = n => n >= 1e9 ? (n / 1e9).toFixed(1).replace('.', ',') + ' Go' : Math.max(0, Math.round(n / 1e6)) + ' Mo';
 const spd = n => n >= 1e6 ? (n / 1e6).toFixed(1).replace('.', ',') + ' Mo/s' : Math.round(n / 1e3) + ' ko/s';
 const eta = s => { if (!s) return ''; const h = Math.floor(s / 3600), m = Math.round(s / 60) % 60; return h ? `${h} h ${String(m).padStart(2, '0')}` : `${Math.max(1, m)} min`; };
 const LAB = {dl: 'En cours', queue: "En file d'attente", err: 'Problème', pause: 'En pause', done: 'Terminés · dans Ma vidéothèque'};
 function openP() { D.open = true; dr.classList.add('on'); bk.classList.add('on'); tick(true); }
 function closeP() { D.open = false; dr.classList.remove('on'); bk.classList.remove('on'); D.ask = null; }
 bar.onclick = e => { openP(); }; pill.onclick = openP; bk.onclick = closeP;
 document.addEventListener('keydown', e => { if (e.key === 'Escape' && D.open) closeP(); });
 async function ctl(h, a) {
  const hs = Array.isArray(h) ? h : [h], k = hs.join(); D.busy[k] = 1;
  const r = await fetch('/api/dl/ctl', {method: 'POST', headers: {'Content-Type': 'application/json', 'X-SavTV': '1'}, body: JSON.stringify({hs, a})}).then(x => x.json()).catch(() => ({err: 'appli injoignable'}));
  delete D.busy[k];
  if (!r.ok) toast(r.err || 'Action impossible', 'err');
  else if (a === 'delete') {
   if (r.left && r.left.length) toast(`${r.left.length} fichier(s) encore sur le PC (utilisé par un autre programme ?) : ${esc(r.left.slice(0, 2).join(', '))}`, 'err', 7000);
   else toast(`${r.n} supprimé${r.n > 1 ? 's' : ''} · ${r.freed ? gb(r.freed) + ' effacés du PC, vérifié' : 'aucun fichier sur le disque'}`, 'ok', 5000);
  }
  tick(true);
 }
 function bulk(k) {
  const L = D.items.filter(x => k === 'all' || x.st === k); if (!L.length) return;
  const size = L.reduce((s, x) => s + (x.done || 0), 0);
  D.bulk = L.map(x => x.h);
  $('#dlc b', dr).textContent = `Supprimer ${L.length} téléchargement${L.length > 1 ? 's' : ''} ?`;
  $('#dlc p', dr).textContent = `${k === 'all' ? 'Tout le panneau' : LAB[k]} : les torrents et leurs fichiers (${gb(size)} sur le disque) sont effacés du PC, et ces titres ne seront plus retéléchargés automatiquement. Les films déjà dans Ma vidéothèque ne sont pas touchés.`;
  $('#dlc', dr).classList.add('on');
 }
 dr.addEventListener('click', e => {
  if (e.target.closest('[data-close]')) return closeP();
  const bk2 = e.target.closest('[data-bulk]'); if (bk2) return bulk(bk2.dataset.bulk);
  const cf = e.target.closest('[data-cf]'); if (cf) { $('#dlc', dr).classList.remove('on'); if (cf.dataset.cf === 'yes' && D.bulk) { const s = new Set(D.bulk); $$('.dli', dr).forEach(x => { if (s.has(x.dataset.h)) x.classList.add('gone'); }); setTimeout(() => { D.items = D.items.filter(y => !s.has(y.h)); render(); }, 300); ctl(D.bulk, 'delete'); } D.bulk = null; return; }
  const all = e.target.closest('[data-all]'); if (all) { D.items.forEach(x => { if (x.st === 'dl' || x.st === 'queue') x.st = 'pause'; }); render(); return ctl('all', 'pause'); }
  if (e.target.closest('.more')) { D.more = !D.more; return render(); }
  const it = e.target.closest('.dli'); if (!it) return;
  const h = it.dataset.h, x = D.items.find(y => y.h === h); if (!x) return;
  const b = e.target.closest('button[data-a]'); if (!b) return;
  const a = b.dataset.a;
  if (a === 'pause' || a === 'resume') { x.st = a === 'pause' ? 'pause' : 'dl'; x.spd = 0; render(); return ctl(h, a); }   // réponse immédiate, confirmée au rafraîchissement
  if (a === 'del') { D.ask = h; return render(); }
  if (a === 'no') { D.ask = null; return render(); }
  if (a === 'yes') { D.ask = null; it.classList.add('gone'); setTimeout(() => { D.items = D.items.filter(y => y.h !== h); render(); }, 300); return ctl(h, 'delete'); }
 });
 function el(x) {
  let e = D.els[x.h];
  if (!e) {
   e = document.createElement('div'); e.className = 'dli'; e.dataset.h = x.h;
   e.innerHTML = `<div class="po"></div><div class="bd"><div class="tt"></div><div class="sb"></div><div class="pb"><i></i></div><div class="mt"><span class="l"></span><span class="r"></span></div></div><div class="ac"><button class="ib" data-a="pause"></button><button class="ib red" data-a="del" title="Supprimer">${ic('x')}</button></div><div class="cf"><b></b><div><button class="y" data-a="yes">Supprimer</button><button data-a="no">Annuler</button></div></div>`;
   D.els[x.h] = e;
  }
  const po = $('.po', e);
  if (po.dataset.u !== (x.img || '')) { po.dataset.u = x.img || ''; po.style.backgroundImage = x.img ? `url("${img(x.img, 104, 156)}")` : ''; po.innerHTML = x.img ? '' : ic('film'); }
  e.className = 'dli ' + x.st + (D.ask === x.h ? ' ask' : '');
  $('.tt', e).textContent = x.t; $('.tt', e).title = x.raw;
  $('.sb', e).textContent = x.sub || (x.raw !== x.t ? x.raw : '');
  $('.pb i', e).style.width = x.pct + '%';
  $('.l', e).textContent = x.st === 'done' ? 'Terminé · ' + gb(x.size) : `${String(x.pct).replace('.', ',')} % · ${gb(x.done)} / ${gb(x.size)}`;
  $('.r', e).textContent = x.st === 'dl' ? (x.spd ? spd(x.spd) + (x.eta ? ' · ' + eta(x.eta) : '') : (x.stalled ? 'Recherche de sources…' : 'Démarrage…')) : x.st === 'pause' ? 'En pause' : x.st === 'queue' ? 'En attente' : x.st === 'err' ? 'Erreur' : '';
  const pb = $('[data-a=pause],[data-a=resume]', e), run = x.st === 'dl' || x.st === 'queue';
  pb.style.display = x.st === 'done' ? 'none' : ''; pb.dataset.a = run ? 'pause' : 'resume'; pb.title = run ? 'Mettre en pause' : 'Reprendre'; pb.innerHTML = ic(run ? 'pause' : 'play');
  $('.cf b', e).textContent = `Supprimer « ${x.t} » et ses fichiers ?`;
  return e;
 }
 function render() {
  const groups = {}; D.items.forEach(x => (groups[x.st] = groups[x.st] || []).push(x));
  const keep = new Set(), frag = [];
  ['dl', 'queue', 'err', 'pause', 'done'].forEach(k => {
   const L = groups[k]; if (!L) return;
   const sec = document.createElement('div'); sec.className = 'sec'; sec.innerHTML = `<span>${esc(LAB[k])} · ${L.length}</span>${k === 'dl' || k === 'queue' ? '' : `<button data-bulk="${k}">Tout supprimer</button>`}`; frag.push(sec);
   const lim = k === 'pause' && !D.more ? 8 : 1e9;
   L.slice(0, lim).forEach(x => { keep.add(x.h); frag.push(el(x)); });
   if (L.length > lim) frag.push(Object.assign(document.createElement('button'), {className: 'more', textContent: `Afficher les ${L.length - lim} autres`}));
   else if (k === 'pause' && D.more && L.length > 8) frag.push(Object.assign(document.createElement('button'), {className: 'more', textContent: 'Réduire'}));
  });
  Object.keys(D.els).forEach(h => { if (!keep.has(h)) delete D.els[h]; });
  ls.replaceChildren(...(frag.length ? frag : [Object.assign(document.createElement('div'), {className: 'emp', textContent: 'Aucun téléchargement. Ouvre la fiche d’un film ou d’une série et clique « Télécharger ».'})]));
  const act = D.items.filter(x => x.st === 'dl' || x.st === 'queue'), tot = act.reduce((s, x) => s + x.spd, 0);
  const size = act.reduce((s, x) => s + x.size, 0), done = act.reduce((s, x) => s + x.done, 0), pct = size ? done * 100 / size : 0;
  $('.sum', dr).textContent = act.length ? `${act.length} en cours · ${spd(tot)}` : `${D.items.length} élément${D.items.length > 1 ? 's' : ''}`;
  $('[data-all]', dr).style.display = act.length ? '' : 'none'; $('[data-bulk=all]', dr).style.display = D.items.length ? '' : 'none';
  bar.classList.toggle('on', act.length > 0); pill.classList.toggle('hid', act.length > 0);
  if (act.length) {
   $('.rv', bar).style.strokeDashoffset = (100.5 * (1 - pct / 100)).toFixed(1);
   $('.a', bar).textContent = act.length === 1 ? act[0].t : `${act[0].t} et ${act.length - 1} autre${act.length > 2 ? 's' : ''}`;
   const left = act.reduce((m, x) => Math.max(m, x.eta || 0), 0);
   $('.b', bar).textContent = `${Math.round(pct)} % · ${spd(tot)}${left ? ' · encore ' + eta(left) : ''}`;
  }
 }
 async function tick(now) {
  clearTimeout(D.t);
  const r = await fetch('/api/dl/queue', {headers: {'X-SavTV': '1'}}).then(x => x.json()).catch(() => null);
  const nt = await fetch('/api/dl/notes?since=' + (D.ns || 0), {headers: {'X-SavTV': '1'}}).then(x => x.json()).catch(() => null);
  if (nt && nt.L) { if (D.ns != null) nt.L.forEach(x => toast(esc(x.t), x.kind === 'err' ? 'err' : x.kind === 'ok' ? 'ok' : '', 7000)); D.ns = nt.seq; }
  if (r && Array.isArray(r.items) && !Object.keys(D.busy).length) { D.items = r.items; render(); }
  D.t = setTimeout(tick, D.open ? 1500 : 4000);
 }
 tick();
 return {open: openP, close: closeP, refresh: () => tick(true)};
})();


/* ---------- « Sur quelle télé ? » : choix de la Sav TV qui reçoit les films ---------- */
const PLAT_IC = {Samsung: 'tv', LG: 'tv', 'Android TV': 'tv', 'PC Windows': 'lib', Mac: 'lib', Navigateur: 'link'};
async function choisirTele(auto) {
 let T = null, timer = 0, nomEdit = null;
 modal(`<div class="mbox" style="max-width:640px"><button class="mx" data-close>${ic('x')}</button><h2>Sur quelle télé ?</h2>
  <p>Choisis la Sav TV qui reçoit les films et les séries. Une même télé peut avoir plusieurs Sav TV ouvertes : clique « Montrer » et son code à 4 chiffres s'affiche sur l'écran concerné.</p>
  <div id="tv-list" style="display:flex;flex-direction:column;gap:10px;margin:16px 0"></div>
  <div class="note" id="tv-hint">Une télé manque ? Allume-la et ouvre <b>Sav TV</b> dessus : elle apparaît ici en quelques secondes.</div>
  <div style="display:flex;gap:10px;margin-top:16px;align-items:center"><button class="btn" id="tv-code">Associer avec un code</button><span style="flex:1"></span><button class="btn" data-close>${auto ? 'Plus tard' : 'Fermer'}</button></div></div>`, () => clearTimeout(timer));
 $('#tv-code').onclick = () => { clearTimeout(timer); pairModalCode(); };
 const label = x => x.nom || (x.tv && x.tv !== 'Ce PC' ? x.tv : '') || (x.tv === 'Ce PC' ? 'Ce PC' : x.plat + ' · ' + x.ip);
 const draw = () => {
  const box = $('#tv-list'); if (!box || !T) return;
  if (!T.tvs.length) { box.innerHTML = `<div class="note">${T.err ? '<span class="err">' + esc(T.err) + '</span>' : 'Aucune Sav TV ouverte pour l\'instant.'}</div>`; return; }
  const byIp = {}; T.tvs.forEach(x => (byIp[x.ip] = byIp[x.ip] || []).push(x));
  box.innerHTML = T.tvs.map(x => {
   const n = byIp[x.ip].length > 1 ? ` · Sav TV n°${byIp[x.ip].indexOf(x) + 1} sur ${byIp[x.ip].length}` : '', sel = x.id === T.cible;
   return `<div class="wc${sel ? ' mine' : ''}" data-id="${esc(x.id)}" style="align-items:center;gap:14px;${sel ? 'box-shadow:inset 0 0 0 2px #7cf0b0' : ''}">
    <div class="lo">${ic(PLAT_IC[x.plat] || 'tv')}</div>
    <div style="flex:1;min-width:0">${nomEdit === x.id ? `<input id="tv-nom" value="${esc(x.nom || label(x))}" maxlength="40" style="width:100%;height:34px;border-radius:8px;border:0;padding:0 10px;background:#24242f;color:#fff;font:600 14px Inter,system-ui">`
     : `<b>${esc(label(x))}</b>`}<small>${esc(x.plat)}${x.tv && x.nom ? ' · ' + esc(x.tv) : ''} · ${esc(x.ip)}${n} · code ${esc(x.code)} ${x.ecoute ? '· <span style="color:#7cf0b0">allumée</span>' : '· en veille'}</small></div>
    ${nomEdit === x.id ? `<button class="btn sm" data-a="savenom">OK</button>` : `<button class="btn sm" data-a="nom" title="Renommer (ex. Salon, Chambre)">Renommer</button><button class="btn sm" data-a="montrer">Montrer</button>`}
    <button class="btn sm ${sel ? 'g' : 'p'}" data-a="choisir">${sel ? ic('check') + 'Choisie' : 'Choisir'}</button></div>`;
  }).join('');
  const ni = $('#tv-nom'); if (ni) { ni.focus(); ni.select(); ni.onkeydown = e => { if (e.key === 'Enter') $('[data-a=savenom]').click(); }; }
 };
 const load = async () => { T = await api('api/tvs'); if (!$('#tv-list')) return; if (!nomEdit) draw(); timer = setTimeout(load, 3000); };
 $('#tv-list').addEventListener('click', async e => {
  const b = e.target.closest('button[data-a]'), row = e.target.closest('[data-id]'); if (!b || !row || !T) return;
  const x = T.tvs.find(y => y.id === row.dataset.id); if (!x) return;
  if (b.dataset.a === 'montrer') { const r = await api('api/tv/montrer', {id: x.id}); toast(r.ok ? `Le code ${esc(r.code)} s'affiche sur cette télé` : esc(r.err || 'La télé ne répond pas'), r.ok ? 'ok' : 'err'); }
  if (b.dataset.a === 'nom') { nomEdit = x.id; draw(); }
  if (b.dataset.a === 'savenom') { const v = ($('#tv-nom').value || '').trim(); await api('api/tv/nommer', {id: x.id, nom: v}); x.nom = v; nomEdit = null; draw(); }
  if (b.dataset.a === 'choisir') {
   await api('api/tv/choisir', {id: x.id, nom: label(x)}); T.cible = x.id; draw();
   toast(`Les films partiront sur « ${esc(label(x))} »`, 'ok'); etat();
   setTimeout(() => { clearTimeout(timer); closeModal(); }, 500);
   if (S.pend) { const p = S.pend; S.pend = null; setTimeout(() => lire(p.q, p.title), 600); }
  }
 });
 load();
}
/* à l'ouverture de l'appli : on demande la télé, sauf si la seule Sav TV ouverte est déjà celle choisie */
setTimeout(async () => {
 const T = await api('api/tvs'); if (!T || T.err) return;
 const on = T.tvs.filter(x => x.ecoute);
 if (T.cible && on.length === 1 && on[0].id === T.cible) return;
 if (!$('#modal.on')) choisirTele(true);
}, 900);
