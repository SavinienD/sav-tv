"""Notes de version en français pour la Release : section « ## <version> » de CHANGELOG.md.

python tools/notes.py 2.0.0          -> texte de la section (ou le journal git si elle manque)
python tools/notes.py --pre 2.0.0    -> « oui » si le titre de la section contient « bêta » (pré-version : pas proposée aux PC)
python tools/notes.py --brouillon 2.0.0 -> « oui » si le titre contient « brouillon » (Release en brouillon, invisible)
"""
import os, re, subprocess, sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def section(v):
    txt = open(os.path.join(REPO, 'CHANGELOG.md'), encoding='utf-8').read()
    m = re.search(r'^## +%s\b([^\n]*)\n(.*?)(?=^## |\Z)' % re.escape(v), txt, re.M | re.S)
    return (m.group(1).strip(), m.group(2).strip()) if m else (None, None)


def git_log():
    try:
        prev = subprocess.run(['git', 'describe', '--tags', '--abbrev=0', 'HEAD^'], capture_output=True, text=True, cwd=REPO).stdout.strip()
        rng = [prev + '..HEAD'] if prev else []
        out = subprocess.run(['git', 'log', '--pretty=- %s'] + rng, capture_output=True, text=True, cwd=REPO).stdout.strip()
        return out or '- corrections diverses'
    except OSError:
        return '- corrections diverses'


def main():
    a = sys.argv[1:]
    pre = '--pre' in a and '--brouillon' not in a
    v = [x for x in a if not x.startswith('--')][0]
    title, body = section(v)
    if pre:
        print('oui' if title and re.search(r'b[eê]ta', title, re.I) else 'non'); return
    if '--brouillon' in a:
        print('oui' if title and re.search(r'brouillon', title, re.I) else 'non'); return
    sys.stdout.reconfigure(encoding='utf-8')
    print(body if body else 'Changements :\n\n' + git_log())
    if os.path.exists(os.path.join(REPO, 'dist', 'SavTV-Setup-%s.exe' % v)):
        print('\nInstallation : télécharger `SavTV-Setup-%s.exe` ci-dessous (Windows 10 ou 11). ' % v, end='')
    else:
        print('\n', end='')
    print('Les PC déjà installés se mettent à jour tout seuls (au démarrage puis chaque jour, ou bouton « Mettre à jour » '
          'dans la page Sav TV du PC). Sommes SHA-256 dans `SHA256SUMS.txt`.')


if __name__ == '__main__':
    main()
