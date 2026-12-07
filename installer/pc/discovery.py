"""Sav TV — découverte du PC sur le réseau local (sans dépendance).
mDNS (224.0.0.251:5353) : répond à « savtv.local » (A) et annonce le service DNS-SD _savtv._tcp / _http._tcp
(PTR + SRV + TXT path=/app/index.html). SSDP (239.255.255.250:1900) : répond aux M-SEARCH
(ssdp:all, upnp:rootdevice, urn:schemas-upnp-org:device:Basic:1, urn:savtv:device:SavTV:1) avec LOCATION /savtv.xml.
L'adresse annoncée est celle de l'interface du même sous-réseau que le demandeur (PC à plusieurs cartes)."""
import os, socket, struct, threading, time, uuid

MDNS_ADDR, MDNS_PORT = '224.0.0.251', 5353
SSDP_ADDR, SSDP_PORT = '239.255.255.250', 1900
STATE = {'host': 'savtv', 'port': 8899, 'name': 'Sav TV', 'uuid': None, 'log': None, 'version': '1.0.0', 'stats': {'mdns': 0, 'ssdp': 0}}


def _log(*a):
    f = STATE.get('log')
    if f:
        try: f('discovery', *a)
        except Exception: pass


def local_ips():
    ips = set()
    try:
        for ai in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET): ips.add(ai[4][0])
    except OSError: pass
    p = primary_ip()
    if p: ips.add(p)
    return [i for i in ips if not i.startswith(('127.', '169.254.'))]


def primary_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('10.255.255.255', 1)); return s.getsockname()[0]   # aucun paquet envoyé
    except OSError: return None
    finally: s.close()


def ip_for(peer):
    """IP locale du même /24 (puis /16) que le demandeur, sinon l'IP principale."""
    ips = local_ips()
    for n in (3, 2):
        for i in ips:
            if peer and i.split('.')[:n] == peer.split('.')[:n]: return i
    return primary_ip() or (ips[0] if ips else '127.0.0.1')


# ---------------------------------------------------------------- mDNS
def _qname(data, off):
    labels = []; jumped = False; end = off; hops = 0
    while True:
        if off >= len(data): raise ValueError('nom tronqué')
        ln = data[off]
        if ln & 0xC0 == 0xC0:
            if off + 1 >= len(data): raise ValueError('pointeur tronqué')
            ptr = ((ln & 0x3F) << 8) | data[off + 1]
            if not jumped: end = off + 2
            jumped = True; off = ptr; hops += 1
            if hops > 20: raise ValueError('boucle de pointeurs')
            continue
        if ln == 0:
            if not jumped: end = off + 1
            return '.'.join(labels).lower(), end
        labels.append(data[off + 1:off + 1 + ln].decode('utf-8', 'replace')); off += 1 + ln


def _enc(name):
    out = b''
    for part in name.rstrip('.').split('.'):
        b = part.encode('utf-8')[:63]; out += bytes([len(b)]) + b
    return out + b'\x00'


def _rr(name, rtype, rdata, ttl, flush=True):
    return _enc(name) + struct.pack('!HHIH', rtype, (0x8001 if flush else 0x0001), ttl, len(rdata)) + rdata


def _names():
    h = STATE['host']
    inst = '%s (%s)' % (STATE['name'], socket.gethostname()[:30])
    return h + '.local', inst


def _records(qname, qtype, ip, ttl):
    """Réponses (answers, additionals) pour une question."""
    host, inst = _names(); port = STATE['port']; ans = []; add = []
    a = _rr(host, 1, socket.inet_aton(ip), ttl)
    txt = b''.join(bytes([len(x)]) + x for x in [b'path=/app/index.html', b'app=savtv', ('v=' + STATE['version']).encode(), b'admin=/admin'])
    for svc in ('_savtv._tcp.local', '_http._tcp.local'):
        full = inst + '.' + svc
        srv = _rr(full, 33, struct.pack('!HHH', 0, 0, port) + _enc(host), ttl)
        tx = _rr(full, 16, txt, ttl)
        if qname == svc and qtype in (12, 255):
            ans.append(_rr(svc, 12, _enc(full), ttl, flush=False)); add += [srv, tx, a]
        elif qname == full.lower() and qtype in (33, 16, 255):
            if qtype in (33, 255): ans.append(srv)
            if qtype in (16, 255): ans.append(tx)
            add.append(a)
    if qname == host and qtype in (1, 255): ans.append(a)
    if qname == '_services._dns-sd._udp.local' and qtype in (12, 255):
        ans.append(_rr('_services._dns-sd._udp.local', 12, _enc('_savtv._tcp.local'), ttl, flush=False))
    return ans, add


def _packet(ans, add, qid=0, question=b''):
    flags = 0x8400
    qd = 1 if question else 0
    return struct.pack('!HHHHHH', qid, flags, qd, len(ans), 0, len(add)) + question + b''.join(ans) + b''.join(add)


def mdns_handle(data, peer):
    """Renvoie [(paquet, destination)] pour une requête mDNS (testable sans réseau)."""
    if len(data) < 12: return []
    qid, flags, qd, an, ns, ar = struct.unpack('!HHHHHH', data[:12])
    if flags & 0x8000 or qd == 0 or qd > 32: return []          # réponse ou rien à faire
    off = 12; outs = []; ip = ip_for(peer[0]); legacy = peer[1] != MDNS_PORT
    host, inst = _names()
    for _ in range(qd):
        name, off = _qname(data, off)
        if off + 4 > len(data): break
        qtype, qclass = struct.unpack('!HH', data[off:off + 4]); qstart = off; off += 4
        ans, add = _records(name, qtype, ip, 10 if legacy else 120)
        if not ans: continue
        STATE['stats']['mdns'] += 1
        if legacy:   # résolveur classique (port source != 5353) : réponse unicast avec la question
            q = _enc(name) + struct.pack('!HH', qtype, 1)
            outs.append((_packet(ans, add, qid, q), peer))
        elif qclass & 0x8000:   # bit QU : réponse unicast demandée
            outs.append((_packet(ans, add), peer))
        else:
            outs.append((_packet(ans, add), (MDNS_ADDR, MDNS_PORT)))
    return outs


def _mcast_socket(group, port):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(('', port))
    joined = 0
    for ip in local_ips() or ['0.0.0.0']:
        try:
            s.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, socket.inet_aton(group) + socket.inet_aton(ip)); joined += 1
        except OSError: pass
    if not joined: s.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, socket.inet_aton(group) + socket.inet_aton('0.0.0.0'))
    s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 255 if port == MDNS_PORT else 2)
    return s


def _announce_mdns(s):
    host, inst = _names()
    for ip in local_ips():
        try:
            s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(ip))
            ans = []
            for q, t in ((host, 1), ('_savtv._tcp.local', 12), ('_http._tcp.local', 12)):
                a, ad = _records(q, t, ip, 120); ans += a + ad
            s.sendto(_packet(ans, []), (MDNS_ADDR, MDNS_PORT))
        except OSError as e: _log('annonce mdns', ip, e)


def mdns_loop():
    while True:
        try:
            s = _mcast_socket(MDNS_ADDR, MDNS_PORT); s.settimeout(30)
            _log('mDNS prêt', _names()[0], local_ips())
            last = 0; n_ann = 0
            while True:
                if time.time() - last > (2 if n_ann < 3 else 600):
                    _announce_mdns(s); last = time.time(); n_ann += 1
                try: data, peer = s.recvfrom(9000)
                except socket.timeout: continue
                try:
                    for pkt, dst in mdns_handle(data, peer):
                        if dst[0] == MDNS_ADDR:
                            try: s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(ip_for(peer[0])))
                            except OSError: pass
                        s.sendto(pkt, dst)
                except Exception as e: _log('mdns paquet', e)
        except Exception as e:
            _log('mdns err', e); time.sleep(30)


# ---------------------------------------------------------------- SSDP
SSDP_TYPES = ('ssdp:all', 'upnp:rootdevice', 'urn:schemas-upnp-org:device:basic:1', 'urn:savtv:device:savtv:1')


def ssdp_handle(data, peer):
    try: txt = data.decode('utf-8', 'replace')
    except Exception: return []
    if not txt.upper().startswith('M-SEARCH'): return []
    h = {}
    for line in txt.split('\r\n')[1:]:
        if ':' in line: k, v = line.split(':', 1); h[k.strip().upper()] = v.strip()
    st = h.get('ST', '').lower()
    if st not in SSDP_TYPES: return []
    STATE['stats']['ssdp'] += 1
    ip = ip_for(peer[0]); u = STATE['uuid']
    rst = 'urn:savtv:device:SavTV:1' if st in ('ssdp:all', 'urn:savtv:device:savtv:1') else h.get('ST', '')
    usn = 'uuid:%s' % u if rst.startswith('uuid:') else 'uuid:%s::%s' % (u, rst)
    resp = ('HTTP/1.1 200 OK\r\nCACHE-CONTROL: max-age=1800\r\nEXT:\r\nLOCATION: http://%s:%d/savtv.xml\r\n'
            'SERVER: Windows/10 UPnP/1.0 SavTV/%s\r\nST: %s\r\nUSN: %s\r\nX-SAVTV-URL: http://%s:%d/app/index.html\r\n\r\n'
            % (ip, STATE['port'], STATE['version'], rst, usn, ip, STATE['port']))
    return [(resp.encode(), peer)]


def ssdp_notify(s):
    for ip in local_ips():
        try:
            s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(ip))
            for nt in ('upnp:rootdevice', 'urn:savtv:device:SavTV:1'):
                m = ('NOTIFY * HTTP/1.1\r\nHOST: 239.255.255.250:1900\r\nCACHE-CONTROL: max-age=1800\r\nLOCATION: http://%s:%d/savtv.xml\r\n'
                     'NT: %s\r\nNTS: ssdp:alive\r\nSERVER: Windows/10 UPnP/1.0 SavTV/%s\r\nUSN: uuid:%s::%s\r\n\r\n' % (ip, STATE['port'], nt, STATE['version'], STATE['uuid'], nt))
                s.sendto(m.encode(), (SSDP_ADDR, SSDP_PORT))
        except OSError as e: _log('notify ssdp', ip, e)


def ssdp_loop():
    while True:
        try:
            s = _mcast_socket(SSDP_ADDR, SSDP_PORT); s.settimeout(30)
            _log('SSDP prêt'); last = 0
            while True:
                if time.time() - last > 900: ssdp_notify(s); last = time.time()
                try: data, peer = s.recvfrom(4096)
                except socket.timeout: continue
                try:
                    for pkt, dst in ssdp_handle(data, peer): s.sendto(pkt, dst)
                except Exception as e: _log('ssdp paquet', e)
        except Exception as e:
            _log('ssdp err', e); time.sleep(30)


def device_xml(ip):
    return ('<?xml version="1.0"?>\n<root xmlns="urn:schemas-upnp-org:device-1-0"><specVersion><major>1</major><minor>0</minor></specVersion>'
            '<URLBase>http://%s:%d/</URLBase><device><deviceType>urn:savtv:device:SavTV:1</deviceType><friendlyName>%s (%s)</friendlyName>'
            '<manufacturer>Sav TV</manufacturer><modelName>Sav TV</modelName><modelNumber>%s</modelNumber><UDN>uuid:%s</UDN>'
            '<presentationURL>http://%s:%d/app/index.html</presentationURL></device></root>'
            % (ip, STATE['port'], STATE['name'], socket.gethostname(), STATE['version'], STATE['uuid'], ip, STATE['port'])).encode()


def start(port=8899, host='savtv', name='Sav TV', uid=None, log=None, version='1.0.0'):
    STATE.update(port=port, host=host, name=name, uuid=uid or str(uuid.uuid4()), log=log, version=version)
    for fn in (mdns_loop, ssdp_loop): threading.Thread(target=fn, daemon=True, name=fn.__name__).start()
