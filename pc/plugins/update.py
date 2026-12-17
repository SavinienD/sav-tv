"""Extension « update » de la page du PC : état des mises à jour et bouton « Mettre à jour ».
GET /api/pc/update -> état ; POST /api/pc/update/lancer -> vérification et installation tout de suite."""
import os, sys, threading, time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import savtv_update as su

INFO = {'titre': 'Mises à jour', 'ordre': 90}
_BUSY = []


def _peek(u):
    try: u.latest()
    except Exception as e: u.log('vérification impossible', repr(e))
    finally: _BUSY.clear()


def start(c):
    """Au démarrage du service (20 s) : tâche d'une ancienne version réécrite tout de suite après une mise à jour."""
    su.setup(c['data'], c['home'], c.get('port', 8899), c.get('log'))


def handle(req):
    c = req['ctx']
    u = su.setup(c['data'], c['home'], c.get('port', 8899), c.get('log'))
    if req['method'] == 'GET' and not req['parts']:
        if time.time() - u.state().get('last_check', 0) > 6 * 3600 and not _BUSY:   # sans bloquer la page
            _BUSY.append(1); threading.Thread(target=_peek, args=(u,), daemon=True).start()
        return 200, su.status()
    if req['method'] == 'POST' and req['parts'] == ['lancer']: return 200, su.request()
    return 404, {'err': 'route inconnue'}
