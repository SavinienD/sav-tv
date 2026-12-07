"""dnsguard : délai borné pour la résolution DNS de tout le relais Sav TV (box saturée / DNS lent).
Les délais de urllib, http.client et requests ne couvrent PAS socket.getaddrinfo : un DNS lent bloque un thread
sans limite (vu le 07/12 au soir). install() remplace socket.getaddrinfo par une version qui :
  - répond depuis un cache (5 min) ; garde la dernière réponse valable si le DNS échoue ou traîne ;
  - n'attend jamais plus de TIMEOUT secondes (SAVTV_DNS_TIMEOUT, 6 par défaut) : sinon socket.gaierror ;
  - ne lance qu'une résolution à la fois par nom (les autres threads la rejoignent).
Adresses IP littérales, localhost et None : passées telles quelles. À importer AVANT twfast (qui chaîne son propre cache)."""
import os, socket, threading, time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FTimeout

TIMEOUT = float(os.environ.get('SAVTV_DNS_TIMEOUT', '6'))
TTL = 300; MAXC = 1024
_ORIG = getattr(socket.getaddrinfo, '_savtv_orig', socket.getaddrinfo)
_C = {}; _F = {}; _L = threading.Lock()
_POOL = ThreadPoolExecutor(8, thread_name_prefix='dns')


def _literal(h):
    if not h or h == 'localhost': return True
    for fam in (socket.AF_INET, socket.AF_INET6):
        try: socket.inet_pton(fam, h.split('%')[0]); return True
        except (OSError, ValueError): pass
    return False


def getaddrinfo(host, port, *a, **k):
    h = host.decode() if isinstance(host, (bytes, bytearray)) else host
    if h is None or _literal(str(h)): return _ORIG(host, port, *a, **k)
    key = (str(h).lower(), port, a, tuple(sorted(k.items())))
    now = time.time()
    with _L:
        c = _C.get(key)
        if c and now - c[0] < TTL: return c[1]
        f = _F.get(key)
        if f is None or f.done(): f = _F[key] = _POOL.submit(_ORIG, host, port, *a, **k)
    try: r = f.result(TIMEOUT)
    except FTimeout:
        if c: return c[1]
        raise socket.gaierror(socket.EAI_AGAIN, 'DNS trop lent (%s, > %g s)' % (h, TIMEOUT))
    except OSError:
        if c: return c[1]
        raise
    with _L:
        _C[key] = (time.time(), r); _F.pop(key, None)
        if len(_C) > MAXC:
            for kk in sorted(list(_C), key=lambda x: _C[x][0])[:MAXC // 4]: _C.pop(kk, None)
    return r


getaddrinfo._savtv_orig = _ORIG


def install():
    """Idempotent : n'empile pas deux fois la garde."""
    if getattr(socket.getaddrinfo, '_savtv_orig', None) is None: socket.getaddrinfo = getaddrinfo
    return socket.getaddrinfo
