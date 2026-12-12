#!/usr/bin/env python3
"""Shared helpers for tools/entity_pages.py (pre-rendered SEO pages, Dec 12, 2026). Standard library only."""
import json, os, re, html, shutil, sys, datetime
E = lambda s: html.escape("" if s is None else str(s), quote=True)
SC = "<" + "/script>"

def slug(s, maxlen=90):
    s = str(s).lower().replace("&", " and ").replace("'", "").replace("\u2019", "")
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    if len(s) > maxlen: s = s[:maxlen].rsplit("-", 1)[0]
    return s or "item"

def trunc(s, n):
    s = re.sub(r"\s+", " ", str(s or "")).strip()
    return s if len(s) <= n else s[:n - 1].rsplit(" ", 1)[0].rstrip(",;:.") + "\u2026"

CSS = """<style>:root{--bg:#f6f7f9;--card:#fff;--ink:#16202c;--mut:#5a6676;--line:#dde2ea;--acc:#1f4e8c;--up:#0a7a3d;--down:#b42318}@media(prefers-color-scheme:dark){:root{--bg:#10151c;--card:#18202a;--ink:#e9eef4;--mut:#9eabba;--line:#2b3644;--acc:#8fb6ff;--up:#4ade80;--down:#f87171}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.6 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}header.top,main{max-width:900px;margin:0 auto;padding:16px 18px 0}header.top a{color:var(--ink);font-weight:800;text-decoration:none;font-size:18px}
h1{font-size:clamp(26px,4.5vw,38px);line-height:1.15;margin:14px 0 8px}h2{font-size:20px;margin:26px 0 8px}h3{font-size:17px;margin:16px 0 4px}a{color:var(--acc)}.card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:16px 18px;margin:14px 0}
.big{font-size:clamp(30px,6vw,44px);font-weight:800;margin:4px 0}.mut{color:var(--mut)}.crumb{font-size:14px;color:var(--mut)}table{width:100%;border-collapse:collapse}th,td{text-align:left;padding:7px 8px;border-bottom:1px solid var(--line);font-size:14px;vertical-align:top}.tw{overflow-x:auto}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:10px}.st{background:var(--bg);border-radius:12px;padding:10px 12px}.st b{display:block;font-size:20px}.links a{display:inline-block;margin:0 12px 6px 0}.up{color:var(--up)}.down{color:var(--down)}
.btn{display:inline-block;background:var(--acc);color:#fff;text-decoration:none;font-weight:700;border-radius:10px;padding:10px 16px}@media(prefers-color-scheme:dark){.btn{color:#0b1220}}ul.plain{padding-left:18px}ul.plain li{margin:6px 0}</style>"""

def page(site, title, body, ld):
    lds = "".join('<script type="application/ld+json">' + json.dumps(x, ensure_ascii=False).replace("</", "<\\/") + SC for x in ld)
    return ('<!doctype html>\n<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">\n<meta name="color-scheme" content="light dark">\n'
            "<title>" + E(title) + "</title>\n" + CSS + lds + '\n</head><body>\n<header class="top"><a href="/">' + E(site) + "</a></header>\n<main>\n" + body + "\n</main>\n</body></html>\n")

def crumbs(base, items):
    return {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": base + u} for i, (n, u) in enumerate(items)]}
def crumbhtml(items):
    parts = ['<a href="%s">%s</a>' % (E(u), E(n)) for n, u in items[:-1]] + [E(items[-1][0])]
    return '<p class="crumb">' + " \u203a ".join(parts) + "</p>"
def faqld(faq):
    return {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]}
def faqhtml(faq): return "<h2>Questions</h2>" + "".join("<h3>" + E(q) + "</h3><p>" + E(a) + "</p>" for q, a in faq)
def table(hdr, rows): return '<div class="tw"><table><tr>' + "".join("<th>" + h + "</th>" for h in hdr) + "</tr>" + "".join("<tr>" + "".join("<td>" + c + "</td>" for c in r) + "</tr>" for r in rows) + "</table></div>"

class Out:
    """Collects generated pages. Generated folders are rebuilt each run from data that only grows (archives), so no page disappears."""
    def __init__(self, root, dirs):
        self.root, self.pages = root, []
        for d in dirs:
            p = os.path.join(root, d)
            if os.path.isdir(p): shutil.rmtree(p)
    def write(self, rel, content, desc):
        rel = rel.lstrip("/")
        if not rel.endswith("index.html"): rel = rel.rstrip("/") + "/index.html"
        path = os.path.join(self.root, rel); os.makedirs(os.path.dirname(path), exist_ok=True)
        open(path, "w", encoding="utf-8").write(content); self.pages.append((rel, trunc(desc, 300)))

def region_json(text, name):
    for a, b in (("/*DATA:%s:START*/" % name, "/*DATA:%s:END*/" % name),):
        i = text.index(a) + len(a); j = text.index(b)
        return json.loads(text[i:j].split("=", 1)[1].strip().rstrip(";"))

def load_json(root, rel, default):
    p = os.path.join(root, rel)
    try: return json.load(open(p, encoding="utf-8"))
    except Exception: return default
def save_json(root, rel, obj):
    p = os.path.join(root, rel); os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f: json.dump(obj, f, ensure_ascii=False, separators=(",", ":"), sort_keys=True)

def fill(h, id_, inner):
    """Put pre-rendered HTML inside the element with this id (between <!--PR--> markers, so re-runs replace it). JS still re-renders on load."""
    pat = re.compile(r'(id="%s"[^>]*>)(?:<!--PR-->.*?<!--/PR-->|[^<]*)' % re.escape(id_), re.S)
    if not pat.search(h):
        print("::warning::prerender target missing: " + id_, file=sys.stderr); return h
    return pat.sub(lambda m0: m0.group(1) + "<!--PR-->" + inner + "<!--/PR-->", h, count=1)

def set_links(h, section, before):
    block = "<!--ENTITY:LINKS:START-->" + section + "<!--ENTITY:LINKS:END-->"
    if "<!--ENTITY:LINKS:START-->" in h:
        return re.sub(r"<!--ENTITY:LINKS:START-->.*?<!--ENTITY:LINKS:END-->", lambda _m: block, h, flags=re.S)
    i = h.find(before)
    if i < 0: i = h.find("<!--SITEKIT:FOOT:START-->")
    return h[:i] + block + "\n" + h[i:]

def fdate(iso, short=False):
    try: d = datetime.date.fromisoformat(str(iso)[:10])
    except Exception: return str(iso or "")
    return d.strftime("%b %-d, %Y" if short else "%B %-d, %Y")
