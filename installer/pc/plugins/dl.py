"""Extension « dl » de la page du serveur : chaîne de téléchargement (Radarr, Sonarr, Prowlarr, qBittorrent) installée par Sav TV.
start(ctx) : au démarrage du service, services relancés au besoin puis configuration par API (dlchain.configure, idempotente),
             nouvel essai si quelque chose manque (Jellyfin pas encore prêt, réseau...), puis de nouveau toutes les 6 h.
GET /api/pc/dl -> état (OK / à réparer) ; POST /api/pc/dl/reparer -> réparation complète en arrière-plan."""
import os, sys, threading, time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import dlchain

INFO = {'titre': 'Téléchargements', 'ordre': 40}
S = {'busy': None, 'last': None, 'err': '', 't': 0, 'cache': None, 'cache_t': 0, 'started': False}
CH = {}


def portable(): return os.environ.get('SAVTV_PORTABLE') == '1'


def chain(ctx):
    k = (ctx['data'], ctx['home'])
    if k not in CH: CH[k] = dlchain.Chain(ctx['data'], ctx['home'], log=ctx.get('log'))
    return CH[k]


def _run(ctx, what):
    ch = chain(ctx); S['busy'] = what
    try:
        if what == 'réparation': r = ch.repair()
        else:
            if not ch.state().get('ports'): ch.install()
            else:
                for app in dlchain.APPS: ch.svc.ensure(app)       # service arrêté à la main ou planté : relancé
            r = ch.configure()
        S['last'] = r; S['err'] = '' if r.get('ok') else (r.get('etat') or '')
    except Exception as e:
        S['err'] = str(e)[:300]; ch.log('dl : %s impossible' % what, repr(e)[:300])
    finally:
        S['busy'] = None; S['t'] = time.time(); S['cache'] = None


def start(ctx):
    if S['started'] or portable(): return
    S['started'] = True

    def loop():
        ch = chain(ctx)
        if not ch.installed() or ch.external(): return
        delay = 60
        while True:
            if not S['busy']: _run(ctx, 'configuration')     # rejouable (~20 s) : relance les services, rattrape les sources refusées en passant
            ok = bool(S['last'] and S['last'].get('ok'))
            delay = 6 * 3600 if ok else min(delay * 2, 900)
            time.sleep(delay)
    threading.Thread(target=loop, daemon=True, name='dl').start()


def _status(ctx):
    ch = chain(ctx)
    if S['busy'] and S['last']: st = dict(S['last'])
    elif S['cache'] and time.time() - S['cache_t'] < 15: st = S['cache']
    else:
        try: st = ch.status()
        except Exception as e: st = {'ok': False, 'etat': 'à réparer', 'checks': [{'n': 'État', 'ok': False, 'detail': str(e)[:200]}], 'installed': ch.installed()}
        S['cache'], S['cache_t'] = st, time.time()
    st = dict(st, occupe=S['busy'], etape=ch.progress if S['busy'] else '', erreur=S['err'], dernier=S['t'], portable=portable())
    if S['busy'] and st.get('installed'): st['etat'] = 'en cours'
    p = (ch.state().get('ports') or {})
    st['liens'] = {dlchain.APPS[a]['name']: 'http://127.0.0.1:%d' % p[a] for a in ('radarr', 'sonarr', 'prowlarr', 'qbittorrent') if a in p}
    return st


def handle(req):
    ctx = req['ctx']
    if req['method'] == 'GET' and not req['parts']: return 200, _status(ctx)
    if req['method'] == 'POST' and req['parts'] == ['reparer']:
        if portable(): return 403, {'err': 'Mode découverte : les téléchargements se règlent dans le Sav TV installé.'}
        ch = chain(ctx)
        if not ch.installed(): return 400, {'err': "Les téléchargements ne sont pas installés : relancez l'installeur de Sav TV avec la case « Téléchargements » cochée."}
        if S['busy']: return 200, {'ok': True, 'message': 'Déjà en cours : ' + S['busy']}
        threading.Thread(target=_run, args=(ctx, 'réparation'), daemon=True, name='dl-reparer').start()
        time.sleep(0.2)
        return 200, {'ok': True, 'message': 'Réparation lancée (1 à 5 minutes).'}
    return 404, {'err': 'route inconnue'}
