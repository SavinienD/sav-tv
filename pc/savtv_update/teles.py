"""Réinstalle la nouvelle appli sur les télés déjà installées (module savtv_tvsetup de DATA\pc).

python -m savtv_update.teles --data <DATA>   -> dernière ligne : {"result": {"<télé>": "ok" | "en_attente" | "erreur: ..."}}
Utilise savtv_tvsetup.installer.redeploy() s'il existe, sinon install() sur chaque télé mémorisée (tvs.json).
Télé éteinte ou action demandée à l'utilisateur = « en_attente » : nouvel essai à la vérification suivante.
"""
import json, os, sys


def main(argv):
    data = argv[argv.index('--data') + 1]
    app = os.path.join(data, 'tv-iptv')
    os.environ.setdefault('SAVTV_WEBAPP_SRC', app)
    if os.path.isdir(os.path.join(data, 'tvsetup')): os.environ.setdefault('SAVTV_TVSETUP_DATA', os.path.join(data, 'tvsetup'))
    sys.path.insert(0, os.path.join(data, 'pc'))
    try:
        from savtv_tvsetup import common, installer
    except ImportError:
        print(json.dumps({'result': {}})); return 0
    if hasattr(installer, 'redeploy'):
        res = installer.redeploy(app=app)
        print(json.dumps({'result': res}, ensure_ascii=False, default=str)); return 0
    out = {}
    for key, tv in sorted(common.load_state().items()):
        name = tv.get('name') or tv.get('model') or tv.get('ip') or key
        if common.is_protected(tv): out[name] = 'ignorée'; continue
        try:
            r = installer.install(tv, report=common.null_reporter)
            st = r.get('status') if isinstance(r, dict) else None
            out[name] = 'ok' if (st == 'ok' or (isinstance(r, dict) and r.get('ok'))) else 'en_attente' if st == 'need_user' else 'erreur: %s' % (r.get('msg') if isinstance(r, dict) else r)
        except Exception as e:
            out[name] = 'en_attente' if isinstance(e, (OSError, TimeoutError)) else 'erreur: %s' % str(e)[:200]
    print(json.dumps({'result': out}, ensure_ascii=False, default=str))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
