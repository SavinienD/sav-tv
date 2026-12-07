"""Sav TV — carte « Installer Sav TV sur une télé » de la page admin (module savtv_tvsetup).

Routes (sous /api/pc/tv/, local seulement ; POST avec X-SavTV-Admin: 1, vérifié par admin.py) :
  GET  state            télés déjà installées, dernière recherche, tâches en cours, adresse du PC
  POST scan             {deep?}  -> recherche des télés (4 à 10 s)
  POST install          {ip, tv?, answers?, web?} -> lance l'installation en tâche de fond -> {job}
  GET  job/<id>         progression {status: run|ok|need_user|error, events, result}
  GET  guide/<marque>   guide HTML (images incluses) : samsung, lg, android, autres, index
  GET  img/<nom>        schéma du guide en data URI
  POST keepalive        entretien des télés LG tout de suite (fait aussi tout seul chaque jour)
  POST redeploy         remise à niveau des télés installées (après une mise à jour)
start(ctx) : à appeler au démarrage du service (entretien quotidien des télés LG, sinon lancé au 1er appel).
Le module savtv_tvsetup est cherché dans : SAVTV_TVSETUP_SRC, <pc>/tvdeploy, <data>/pc/tvdeploy,
<home>/tvdeploy, ~/savtv-tvsetup (poste de développement).
"""
import base64
import json
import os
import re
import sys
import threading
import time
import traceback
import uuid

INFO = {'titre': 'Installer Sav TV sur une télé', 'ordre': 20}

_S = sys.modules.setdefault('savtv_plugin_tv_state', type(sys)('savtv_plugin_tv_state'))   # survit aux rechargements
if not hasattr(_S, 'jobs'):
    _S.jobs, _S.scan, _S.lock, _S.ctx, _S.keepalive = {}, {'t': 0, 'tvs': [], 'err': None}, threading.Lock(), {}, {}

GUIDES = ('index', 'samsung', 'lg', 'android', 'autres')
IMG_RE = re.compile(r'^[a-z0-9_]{1,60}\.(png|jpg)$')
JOB_TTL = 6 * 3600


def _log(*a):
    try:
        _S.ctx.get('log', lambda *x: None)('tv', *a)
    except Exception:
        pass


def _find_src(ctx):
    here = os.path.dirname(os.path.abspath(__file__))
    cands = [os.environ.get('SAVTV_TVSETUP_SRC'), os.path.join(os.path.dirname(here), 'tvdeploy'),
             os.path.join(ctx.get('data') or '', 'pc', 'tvdeploy'), os.path.join(ctx.get('home') or '', 'tvdeploy'),
             os.path.join(os.path.expanduser('~'), 'savtv-tvsetup')]
    for c in cands:
        if c and os.path.isfile(os.path.join(c, 'savtv_tvsetup', '__init__.py')):
            return c
    return None


def _env(ctx):
    """Prépare l'environnement AVANT le premier import de savtv_tvsetup."""
    if ctx.get('data'):
        os.environ.setdefault('SAVTV_TVSETUP_DATA', os.path.join(ctx['data'], 'tvsetup'))
    if ctx.get('appweb'):
        os.environ.setdefault('SAVTV_WEBAPP_SRC', ctx['appweb'])
    for b in ((ctx.get('home') or '') and [os.path.join(ctx['home'], 'bin', 'adb.exe'), os.path.join(ctx['home'], 'tools', 'adb', 'adb.exe')]) or []:
        if os.path.isfile(b):
            os.environ.setdefault('SAVTV_ADB', b)
            break


def _mods(ctx):
    src = _find_src(ctx)
    if not src:
        raise RuntimeError("module d'installation des télés absent (savtv_tvsetup)")
    _env(ctx)
    if src not in sys.path:
        sys.path.insert(0, src)
    from savtv_tvsetup import installer, common, fallback   # noqa: E402
    return installer, common, fallback


def _server(ctx):
    ip, port = ctx.get('ip'), int(ctx.get('port') or 8899)
    return 'http://%s:%d' % (ip, port) if ip else None


def _clean(o):
    """Objet JSON sûr (pas de bytes, pas de secrets connus)."""
    try:
        s = json.dumps(o, ensure_ascii=False, default=str)
    except Exception:
        s = json.dumps(str(o))
    o = json.loads(s)
    if isinstance(o, dict):
        for k in ('passphrase', 'token', 'samsung_auth', 'password'):
            o.pop(k, None)
    return o


# ------------------------------------------------------------------ tâches d'installation
def _job_run(job, ctx, tv, answers, web):
    installer, common, fallback = _mods(ctx)

    def report(ev):
        ev = dict(ev)
        ev.setdefault('t', time.time())
        job['events'].append(_clean(ev))
        del job['events'][:-200]
        if ev.get('pct') is not None:
            job['pct'] = ev['pct']
        if ev.get('msg'):
            job['msg'] = ev['msg']
    try:
        r = installer.install(tv or answers.pop('ip', None), server=_server(ctx), report=report, web_only=web, **answers)
        job['result'] = _clean(r)
        job['status'] = r.get('status', 'error')
    except Exception as e:  # installer.install ne lève pas, mais par sécurité
        job['result'] = {'status': 'error', 'msg': "Erreur inattendue.", 'detail': ''.join(traceback.format_exception(e))[-2000:]}
        job['status'] = 'error'
    job['end'] = time.time()
    _log('install', (tv or {}).get('ip') if isinstance(tv, dict) else tv, job['status'], (job['result'] or {}).get('msg', '')[:120])


def _start_job(ctx, body):
    ip = (body.get('ip') or (body.get('tv') or {}).get('ip') or '').strip()
    if not re.fullmatch(r'\d{1,3}(\.\d{1,3}){3}', ip):
        return 400, {'err': 'adresse de télé invalide'}
    answers = {k: v for k, v in (body.get('answers') or {}).items() if re.fullmatch(r'[a-z_]{2,30}', k or '')}
    answers.pop('force_protected', None)
    with _S.lock:
        now = time.time()
        for k in [k for k, j in _S.jobs.items() if j.get('end') and now - j['end'] > JOB_TTL]:
            _S.jobs.pop(k, None)
        for j in _S.jobs.values():
            if j['ip'] == ip and j['status'] == 'run':
                return 200, {'job': j['id'], 'deja': True}
        tv = body.get('tv') if isinstance(body.get('tv'), dict) else None
        if tv is None:
            tv = next((t for t in _S.scan['tvs'] if t.get('ip') == ip), None)
        if tv is not None:
            tv = dict(tv, ip=ip)
        job = {'id': uuid.uuid4().hex[:12], 'ip': ip, 'status': 'run', 'events': [], 'pct': 0, 'msg': 'Préparation…',
               'start': now, 'end': None, 'result': None}
        _S.jobs[job['id']] = job
    threading.Thread(target=_job_run, args=(job, ctx, tv or ip, answers, bool(body.get('web'))), daemon=True,
                     name='savtv-tv-install-' + ip).start()
    return 200, {'job': job['id']}


# ------------------------------------------------------------------ entretien quotidien
def _daily(ctx):
    time.sleep(600)
    while True:
        try:
            installer, _, _ = _mods(ctx)
            _S.keepalive = {'t': time.time(), 'res': _clean(installer.keepalive_all())}
            _log('entretien des télés', _S.keepalive['res'])
        except Exception as e:
            _S.keepalive = {'t': time.time(), 'err': str(e)[:300]}
        time.sleep(24 * 3600)


def _ensure_daily(ctx):
    if not any(t.name == 'savtv-tv-daily' for t in threading.enumerate()):
        threading.Thread(target=_daily, args=(ctx,), daemon=True, name='savtv-tv-daily').start()


# ------------------------------------------------------------------ guides
def _img_data(common, name):
    if not IMG_RE.match(name or ''):
        return None
    p = os.path.join(str(common.PKG_DIR), 'guides', 'img', name)
    if not os.path.isfile(p):
        return None
    mime = 'image/png' if name.endswith('.png') else 'image/jpeg'
    return 'data:%s;base64,%s' % (mime, base64.b64encode(open(p, 'rb').read()).decode())


def _guide(common, name):
    from savtv_tvsetup.guides import render
    p = os.path.join(str(common.PKG_DIR), 'guides', name + '.md')
    if name not in GUIDES or not os.path.isfile(p):
        return None
    html = render.md_to_html(open(p, encoding='utf-8').read())
    html = re.sub(r'src="img/([^"]+)"', lambda m: 'src="%s"' % (_img_data(common, m.group(1)) or ''), html)
    html = re.sub(r'<a href="(\w+)\.html">', r'<a href="#" data-guide="\1">', html)
    return html


# ------------------------------------------------------------------ point d'entrée
def start(ctx):
    """À appeler une fois au démarrage du service (même ctx que handle) : lance l'entretien quotidien
    (session développeur LG : sans lui, la télé LG supprime Sav TV au bout de ~42 jours)."""
    _S.ctx = ctx
    _ensure_daily(ctx)
    return True


def handle(req):
    ctx, method, parts, body = req.get('ctx') or {}, req.get('method'), req.get('parts') or [], req.get('body') or {}
    _S.ctx = ctx
    p0 = parts[0] if parts else 'state'
    try:
        installer, common, fallback = _mods(ctx)
    except Exception as e:
        return 503, {'err': str(e)}
    _ensure_daily(ctx)
    if p0 == 'state' and method == 'GET':
        inst = []
        for key, t in common.load_state().items():
            if t.get('installed'):
                inst.append({k: t.get(k) for k in ('ip', 'mac', 'platform', 'brand', 'model', 'name', 'pkg_version', 'updated')})
        jobs = [{k: j[k] for k in ('id', 'ip', 'status', 'pct', 'msg', 'start')} for j in _S.jobs.values() if j['status'] == 'run']
        return 200, {'server': _server(ctx) or '', 'installed': inst, 'scan': _S.scan, 'jobs': jobs, 'keepalive': _S.keepalive}
    if p0 == 'scan' and method == 'POST':
        t0 = time.time()
        try:
            tvs = installer.scan(deep=bool(body.get('deep')))
            for t in tvs:
                t['protected'] = bool(common.is_protected(t))
            _S.scan = {'t': time.time(), 'tvs': _clean(tvs), 'err': None, 's': round(time.time() - t0, 1)}
        except Exception as e:
            _S.scan = {'t': time.time(), 'tvs': [], 'err': str(e)[:300]}
        return 200, _S.scan
    if p0 == 'install' and method == 'POST':
        return _start_job(ctx, body)
    if p0 == 'job' and method == 'GET' and len(parts) > 1:
        j = _S.jobs.get(parts[1])
        if not j:
            return 404, {'err': 'tâche inconnue'}
        try:
            since = max(0, int((req.get('query') or {}).get('since') or 0))
        except ValueError:
            since = 0
        return 200, {k: j[k] for k in ('id', 'ip', 'status', 'pct', 'msg', 'result')} | {'events': j['events'][since:], 'n': len(j['events'])}
    if p0 == 'guide' and method == 'GET' and len(parts) > 1:
        h = _guide(common, parts[1])
        return (200, {'html': h}) if h else (404, {'err': 'guide inconnu'})
    if p0 == 'img' and method == 'GET' and len(parts) > 1:
        d = _img_data(common, parts[1])
        return (200, {'data': d}) if d else (404, {'err': 'image inconnue'})
    if p0 == 'keepalive' and method == 'POST':
        _S.keepalive = {'t': time.time(), 'res': _clean(installer.keepalive_all())}
        return 200, _S.keepalive
    if p0 == 'redeploy' and method == 'POST':
        return 200, {'res': _clean(installer.redeploy(force=bool(body.get('force'))))}
    return 404, {'err': 'route inconnue'}
