/* Sav TV : lanceur (ES5, Tizen 3 / Chrome 47 / webOS 3+).
 * Trouve le PC Sav TV puis charge l'appli depuis <serveur>/app/ DANS ce document
 * (base href) : l'appli garde l'accès aux API de la télé (tizen, webOS) et se met à
 * jour toute seule quand le PC est mis à jour.
 * Ordre de recherche : localStorage savtv_server -> adresses gravées (boot-config.js)
 * -> balayage du /24 (du PC connu et de la télé) sur :8899/ping.
 */
(function () {
  'use strict';
  var CFG = window.SAVTV_BOOT || {}, PORT = CFG.port || 8899, SHIM = window.SAVTV_SHIM || {};
  var st = document.getElementById('svb_st'), hl = document.getElementById('svb_hl'),
      bt = document.getElementById('svb_bt'), sp = document.getElementById('svb_sp'), vr = document.getElementById('svb_vr');
  var busy = false, loaded = false, tries = 0, timer = 0, lastScan = 0;
  if (vr) vr.textContent = 'Lanceur ' + (CFG.version || '?') + (CFG.platform ? ' · ' + CFG.platform : '');

  function norm(s) {
    if (!s) return '';
    s = String(s).replace(/^\s+|\s+$/g, '');
    if (!/^https?:\/\//i.test(s)) s = 'http://' + s;
    var m = /^(https?:\/\/[^\/?#]+)/i.exec(s);
    if (!m) return '';
    var h = m[1];
    if (!/:\d+$/.test(h) && !/^https:/i.test(h)) h += ':' + PORT;
    return h + '/';
  }
  function hostOf(u) { var m = /^https?:\/\/([^\/:]+)/i.exec(u || ''); return m ? m[1] : ''; }
  function ls(k, v) { try { if (v === undefined) return localStorage.getItem(k); if (v === null) localStorage.removeItem(k); else localStorage.setItem(k, v); } catch (e) {} return null; }
  function say(t, help, retry) {
    if (st) st.textContent = t;
    if (hl) { hl.innerHTML = help || ''; hl.style.display = help ? 'block' : 'none'; }
    if (bt) bt.style.display = retry ? 'block' : 'none';
    if (sp) sp.style.display = retry ? 'none' : 'block';
  }
  function log(t) { try { console.log('[savtv-boot] ' + t); } catch (e) {} }

  /* GET url, rappel cb(texte|null) ; abandon après ms. */
  function get(url, ms, cb) {
    var x = new XMLHttpRequest(), done = false;
    var to = setTimeout(function () { if (done) return; done = true; try { x.abort(); } catch (e) {} cb(null); }, ms);
    x.onreadystatechange = function () {
      if (x.readyState !== 4 || done) return;
      done = true; clearTimeout(to);
      cb(x.status === 200 ? x.responseText : null);
    };
    try { x.open('GET', url, true); x.send(); } catch (e) { if (!done) { done = true; clearTimeout(to); cb(null); } }
  }
  function ping(srv, ms, cb) { get(srv + 'ping?b=' + (+new Date()), ms, function (t) { cb(t !== null && /ok/.test(t)); }); }

  /* Essaie une liste d'adresses une par une. */
  function trySeq(list, ms, cb) {
    var i = 0;
    (function next() {
      if (i >= list.length) return cb(null);
      var s = list[i++];
      ping(s, ms, function (ok) { if (ok) cb(s); else next(); });
    })();
  }
  /* Balayage parallèle d'un ou plusieurs préfixes a.b.c. */
  function scan(prefixes, cb) {
    var q = [], found = null, running = 0, P = 24;
    for (var p = 0; p < prefixes.length; p++) for (var n = 1; n < 255; n++) q.push('http://' + prefixes[p] + '.' + n + ':' + PORT + '/');
    if (!q.length) return cb(null);
    function pump() {
      while (running < P && q.length && !found) {
        running++;
        (function (s) {
          ping(s, 1500, function (ok) {
            running--;
            if (ok && !found) { found = s; return cb(s); }
            if (found) return;
            if (q.length) pump(); else if (running === 0) cb(null);
          });
        })(q.shift());
      }
    }
    pump();
  }
  function prefixOf(ip) { var m = /^(\d+\.\d+\.\d+)\.\d+$/.exec(ip || ''); return m ? m[1] : ''; }

  function tvIp(cb) {
    var done = false;
    function fin(ip) { if (!done) { done = true; cb(ip || ''); } }
    try { if (SHIM.getIp) { SHIM.getIp(fin); setTimeout(function () { fin(''); }, 1500); return; } } catch (e) {}
    try {
      if (window.tizen && tizen.systeminfo) {
        tizen.systeminfo.getPropertyValue('WIFI_NETWORK', function (w) {
          if (w && w.ipAddress && w.status === 'ON') return fin(w.ipAddress);
          tizen.systeminfo.getPropertyValue('ETHERNET_NETWORK', function (e) { fin(e && e.ipAddress); }, function () { fin(''); });
        }, function () { fin(''); });
        setTimeout(function () { fin(''); }, 1500);
        return;
      }
    } catch (e) {}
    fin('');
  }

  function candidates() {
    var c = [], seen = {}, i;
    function add(s) { s = norm(s); if (s && !seen[s]) { seen[s] = 1; c.push(s); } }
    add(ls('savtv_server'));
    var L = [].concat(CFG.servers || [], CFG.server ? [CFG.server] : []);
    for (i = 0; i < L.length; i++) add(L[i]);
    var H = CFG.hostnames || [];
    for (i = 0; i < H.length; i++) { add(H[i]); add(H[i] + '.local'); add(H[i] + '.lan'); add(H[i] + '.home'); }
    return c;
  }

  function findServer(cb) {
    var list = candidates();
    say(tries ? 'Nouvelle tentative de connexion au PC…' : 'Connexion au PC Sav TV…');
    trySeq(list, 2500, function (s) {
      if (s) return cb(s);
      var now = +new Date();
      if (now - lastScan < 50000 && tries > 1) return cb(null);
      lastScan = now;
      say('Recherche du PC Sav TV sur le réseau…');
      tvIp(function (ip) {
        var pre = [], seen = {};
        function addp(p) { if (p && !seen[p]) { seen[p] = 1; pre.push(p); } }
        addp(prefixOf(ip));
        for (var i = 0; i < list.length; i++) addp(prefixOf(hostOf(list[i])));
        log('balayage ' + pre.join(',') + ' (ip télé ' + (ip || '?') + ')');
        scan(pre, cb);
      });
    });
  }

  function offline() {
    busy = false;
    say('Le PC Sav TV ne répond pas',
      'Vérifiez que le PC est <b>allumé</b> et que <b>Sav TV</b> tourne dessus (icône près de l\'horloge),<br>' +
      'et que la télé et le PC sont sur la <b>même box</b>.<br>Nouvel essai automatique dans quelques secondes.', true);
    clearTimeout(timer);
    timer = setTimeout(start, tries < 6 ? 8000 : 20000);
  }

  function start() {
    if (busy || loaded) return;
    busy = true; tries++;
    clearTimeout(timer);
    findServer(function (s) {
      if (!s) return offline();
      ls('savtv_server', s);
      load(s);
    });
  }

  /* Charge <serveur>/app/index.html dans ce document. */
  function load(srv) {
    say('Chargement de Sav TV…');
    var base = srv + 'app/';
    get(base + 'index.html?b=' + (+new Date()), 15000, function (html) {
      if (!html) return offline();
      var doc;
      try { doc = new DOMParser().parseFromString(html, 'text/html'); } catch (e) { doc = null; }
      if (!doc || !doc.body) {
        doc = document.implementation.createHTMLDocument('');
        doc.documentElement.innerHTML = html;
      }
      loaded = true;
      window.SAVTV_BOOT_SERVER = srv;
      var b = document.createElement('base'); b.href = base;
      document.head.insertBefore(b, document.head.firstChild);
      var hn = doc.head ? doc.head.childNodes : [], i, n, scripts = [];
      for (i = 0; i < hn.length; i++) {
        n = hn[i];
        if (n.nodeType !== 1) continue;
        var tg = n.tagName.toLowerCase();
        if (tg === 'script') scripts.push(n);
        else if (tg === 'link' || tg === 'style') document.head.appendChild(document.importNode(n, true));
      }
      var boot = document.getElementById('svb');
      var bn = doc.body.childNodes;
      for (i = 0; i < bn.length; i++) {
        n = bn[i];
        if (n.nodeType === 1 && n.tagName.toLowerCase() === 'script') { scripts.push(n); continue; }
        if (n.nodeType === 1 || n.nodeType === 3) document.body.appendChild(document.importNode(n, true));
      }
      runScripts(scripts, base, function () {
        if (boot && boot.parentNode) boot.parentNode.removeChild(boot);
        fire(document, 'DOMContentLoaded'); fire(window, 'load');
        try { if (SHIM.ready) SHIM.ready(srv); } catch (e) {}
        log('appli chargée depuis ' + base);
      });
    });
  }
  function fire(t, name) { try { var e = document.createEvent('Event'); e.initEvent(name, false, false); t.dispatchEvent(e); } catch (x) {} }
  function abs(u, base) { return /^[a-z][a-z0-9+.-]*:/i.test(u) || u.indexOf('//') === 0 ? u : (u.charAt(0) === '/' ? base.replace(/^(https?:\/\/[^\/]+).*$/, '$1') + u : base + u); }
  function runScripts(list, base, done) {
    var i = 0;
    (function next() {
      if (i >= list.length) return done();
      var o = list[i++], s = document.createElement('script'), src = o.getAttribute('src');
      if (src) {
        var fired = false;
        s.onload = s.onerror = function (ev) {
          if (fired) return; fired = true;
          if (ev && ev.type === 'error') log('script en échec : ' + src);
          next();
        };
        s.src = abs(src, base);
        document.body.appendChild(s);
      } else {
        s.text = o.text || o.textContent || '';
        document.body.appendChild(s);
        next();
      }
    })();
  }

  function exitApp() {
    try { if (SHIM.exit) return SHIM.exit(); } catch (e) {}
    try { tizen.application.getCurrentApplication().exit(); return; } catch (e) {}
    try { window.close(); } catch (e) {}
  }
  document.addEventListener('keydown', function (e) {
    if (loaded) return;
    var k = e.keyCode;
    if (k === 13) { e.preventDefault && e.preventDefault(); if (!busy) start(); }
    else if (k === 10009 || k === 461 || k === 27 || k === 8) { e.preventDefault && e.preventDefault(); exitApp(); }
  });
  window.SAVTV_BOOT_API = { start: start, norm: norm, candidates: candidates, scan: scan, forget: function () { ls('savtv_server', null); } };
  start();
})();
