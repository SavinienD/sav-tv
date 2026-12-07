"""Rend les guides Markdown en HTML autonomes (images copiées à côté).

    python -m savtv_tvsetup.guides.render [dossier_sortie]   (défaut : build/guides)
Sous-ensemble Markdown : titres, paragraphes, listes, tableaux, images, liens, **gras**, `code`, > citations.
"""
import html
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CSS = """body{font:18px/1.55 'Segoe UI',Arial,sans-serif;background:#0e0e14;color:#ececf2;margin:0}
main{max-width:980px;margin:0 auto;padding:32px 28px 80px}h1{font-size:40px;margin:.2em 0 .6em}
h2{font-size:28px;margin:1.6em 0 .5em;border-top:1px solid #2a2a36;padding-top:1em}h3{font-size:22px}
a{color:#ff7d94}img{max-width:100%;border-radius:14px;margin:.6em 0;border:1px solid #2a2a36}
code{background:#22222e;padding:.1em .4em;border-radius:6px;font-size:.95em}
table{border-collapse:collapse;width:100%;margin:1em 0}td,th{border:1px solid #33333f;padding:8px 10px;vertical-align:top}
th{background:#1c1c26;text-align:left}blockquote{margin:1em 0;padding:.6em 1em;background:#1a1a24;border-left:4px solid #ff4f6e;border-radius:8px}
li{margin:.25em 0}nav{font-size:15px;color:#9a9aac}"""


def inline(t: str) -> str:
    t = html.escape(t, quote=False)
    t = re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", r'<img alt="\1" src="\2">', t)
    t = re.sub(r"\[([^\]]+)\]\(([^)]+?)\.md\)", r'<a href="\2.html">\1</a>', t)
    t = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', t)
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    return t


def md_to_html(md: str) -> str:
    out, lines, i = [], md.splitlines(), 0
    while i < len(lines):
        ln = lines[i]
        if not ln.strip():
            i += 1
            continue
        m = re.match(r"^(#{1,4})\s+(.*)", ln)
        if m:
            n = len(m.group(1))
            out.append(f"<h{n}>{inline(m.group(2))}</h{n}>")
            i += 1
            continue
        if ln.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            head, body = rows[0], [r for r in rows[1:] if not all(re.match(r"^:?-+:?$", c) for c in r)]
            out.append("<table><tr>" + "".join(f"<th>{inline(c)}</th>" for c in head) + "</tr>" +
                       "".join("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>" for r in body) + "</table>")
            continue
        if re.match(r"^\s*([-*]|\d+\.)\s+", ln):
            ordered = bool(re.match(r"^\s*\d+\.", ln))
            items = []          # [texte_html, [sous-éléments]]
            LI = r"^(\s*)([-*]|\d+\.)\s+(.*)"
            while i < len(lines):
                cur = lines[i]
                m = re.match(LI, cur)
                if m and (len(m.group(1)) < 2 or not items):
                    items.append([inline(m.group(3)), []])
                elif m:
                    items[-1][1].append(inline(m.group(3)))
                elif cur.startswith("  ") and cur.strip() and items:
                    items[-1][0] += "<br>" + inline(cur.strip())
                else:
                    break
                i += 1
            tag = "ol" if ordered else "ul"
            out.append(f"<{tag}>" + "".join(
                f"<li>{t}" + (("<ul>" + "".join(f"<li>{s}</li>" for s in sub) + "</ul>") if sub else "") + "</li>"
                for t, sub in items) + f"</{tag}>")
            continue
        if ln.startswith(">"):
            buf = []
            while i < len(lines) and lines[i].startswith(">"):
                buf.append(lines[i].lstrip("> "))
                i += 1
            out.append("<blockquote>" + inline(" ".join(buf)) + "</blockquote>")
            continue
        buf = []
        while i < len(lines) and lines[i].strip() and not re.match(r"^(#|\||>|\s*([-*]|\d+\.)\s)", lines[i]):
            buf.append(lines[i])
            i += 1
        out.append("<p>" + inline(" ".join(buf)) + "</p>")
    return "\n".join(out)


def render(dest=None) -> Path:
    dest = Path(dest) if dest else HERE.parent.parent / "build" / "guides"
    dest.mkdir(parents=True, exist_ok=True)
    if (HERE / "img").is_dir():
        shutil.copytree(HERE / "img", dest / "img", dirs_exist_ok=True)
    pages = sorted(HERE.glob("*.md"))
    for p in pages:
        md = p.read_text("utf-8")
        title = re.search(r"^#\s+(.*)", md, re.M)
        nav = '<nav><a href="index.html">Sommaire</a> · ' + " · ".join(
            f'<a href="{q.stem}.html">{q.stem.capitalize()}</a>' for q in pages if q.stem != "index") + "</nav>"
        body = md_to_html(md)
        (dest / f"{p.stem}.html").write_text(
            f"<!DOCTYPE html><html lang=fr><head><meta charset=utf-8><title>{html.escape(title.group(1) if title else p.stem)}</title>"
            f"<meta name=viewport content='width=device-width'><style>{CSS}</style></head><body><main>{nav}{body}</main></body></html>",
            "utf-8")
    return dest


if __name__ == "__main__":
    print(render(sys.argv[1] if len(sys.argv) > 1 else None))
