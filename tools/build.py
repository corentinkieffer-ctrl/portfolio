#!/usr/bin/env python3
"""Génère le site dans docs/ à partir de content/ et photos/.

    python3 tools/build.py

Les photos sont converties en WebP (plusieurs tailles) dans public/img/.
Les conversions déjà faites sont réutilisées : seul ce qui a changé est refait.
Nécessite cwebp (brew install webp). Aucune autre dépendance.
"""
import datetime
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent.parent
CONTENT = ROOT / "content"
PHOTOS = ROOT / "photos"
ASSETS = ROOT / "assets"
OUT = ROOT / "docs"  # dossier publié par GitHub Pages
CACHE = ROOT / ".cache"
WIDTHS = (400, 800, 1400, 2200)
QUALITY_SMALL = 80  # vignettes (≤ 800 px)
QUALITY_LARGE = 75  # grandes tailles

site = json.loads((CONTENT / "site.json").read_text())
prints = json.loads((CONTENT / "prints.json").read_text())
projects = []
for f in sorted((CONTENT / "projects").glob("*.json")):
    p = json.loads(f.read_text())
    p["slug"] = f.stem
    if not p.get("hidden"):
        projects.append(p)
projects.sort(key=lambda p: (p["category"], p.get("order", 999)))

esc = html.escape
warnings = []

# ---------------------------------------------------------------- images

CACHE.mkdir(exist_ok=True)
dims_file = CACHE / "dims.json"
dims_cache = json.loads(dims_file.read_text()) if dims_file.exists() else {}
jobs = {}  # out path -> (src path, width)


def dims(rel):
    src = PHOTOS / rel
    st = src.stat()
    key = f"{rel}|{st.st_mtime_ns}|{st.st_size}"
    if key not in dims_cache:
        out = subprocess.run(["sips", "-g", "pixelWidth", "-g", "pixelHeight", str(src)],
                             capture_output=True, text=True).stdout
        vals = [int(l.split(":")[1]) for l in out.splitlines() if "pixel" in l]
        dims_cache[key] = vals
    return dims_cache[key]


def variants(rel):
    """Schedule WebP variants; return [(url, width)], (w, h)."""
    w, h = dims(rel)
    stem = os.path.splitext(rel)[0]
    sizes = sorted({min(t, w) for t in WIDTHS})
    out = []
    for t in sizes:
        url = f"/img/{stem}-{t}.webp"
        jobs[OUT / url.lstrip("/")] = (PHOTOS / rel, t, w)
        out.append((url, t))
    return out, (w, h)


PAGE_IMAGES = {}  # images de la page en cours, pour les données structurées


def img(rel, sizes, alt="", eager=False, cls=""):
    if not (PHOTOS / rel).exists():
        warnings.append(f"Photo manquante : photos/{rel}")
        return ""
    vs, (w, h) = variants(rel)
    srcset = ", ".join(f"{u} {t}w" for u, t in vs)
    mid = next((u for u, t in vs if t >= 800), vs[-1][0])
    if not rel.startswith("_video/"):
        PAGE_IMAGES.setdefault(vs[-1][0], alt)
    load = 'fetchpriority="high"' if eager else 'loading="lazy"'
    c = f' class="{cls}"' if cls else ""
    return (f'<img{c} src="{mid}" srcset="{srcset}" sizes="{sizes}" width="{w}" height="{h}" '
            f'alt="{esc(alt)}" {load} decoding="async">')


def largest(rel):
    vs, _ = variants(rel)
    return vs[-1][0]


def lb_attrs(rel):
    """Lien vers la visionneuse : la plus grande image + toutes les tailles."""
    vs, _ = variants(rel)
    return f'href="{vs[-1][0]}" data-lb data-srcset="{", ".join(f"{u} {t}w" for u, t in vs)}"'


# ---------------------------------------------------------------- copyright

YEAR = datetime.date.today().year
AUTHOR = f"{site['name']} {site['surname']}"
NOTICE = f"© {site['since']}-{YEAR} {AUTHOR}. Tous droits réservés / All rights reserved."
LEGAL_URL = f"{site['url']}/legal"


def exif_bytes():
    """Bloc EXIF minimal : Artist + Copyright (ASCII)."""
    import struct
    artist = AUTHOR.encode("ascii", "replace") + b"\0"
    copy = f"Copyright (c) {site['since']}-{YEAR} {AUTHOR}. All rights reserved. No AI training.".encode("ascii", "replace") + b"\0"
    base = 8 + 2 + 2 * 12 + 4
    ifd = struct.pack("<H", 2)
    ifd += struct.pack("<HHII", 0x013B, 2, len(artist), base)
    ifd += struct.pack("<HHII", 0x8298, 2, len(copy), base + len(artist))
    ifd += struct.pack("<I", 0)
    return b"II*\0" + struct.pack("<I", 8) + ifd + artist + copy


def xmp_bytes():
    """Métadonnées IPTC/XMP lues par Google Images, Lightroom, etc."""
    e = html.escape
    return f"""<?xpacket begin="\ufeff" id="W5M0MpCehiHzreSzNTczkc9d"?>
<x:xmpmeta xmlns:x="adobe:ns:meta/">
 <rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">
  <rdf:Description rdf:about=""
    xmlns:dc="http://purl.org/dc/elements/1.1/"
    xmlns:xmpRights="http://ns.adobe.com/xap/1.0/rights/"
    xmlns:photoshop="http://ns.adobe.com/photoshop/1.0/"
    xmlns:plus="http://ns.useplus.org/ldf/xmp/1.0/"
    xmpRights:Marked="True"
    xmpRights:WebStatement="{e(LEGAL_URL)}"
    photoshop:Credit="{e(AUTHOR)}"
    plus:DataMining="http://ns.useplus.org/ldf/vocab/DMI-PROHIBITED-EXCEPTSEARCHENGINEINDEXING"
    plus:OtherConstraints="No reproduction, AI/ML training or text and data mining without written permission. Rights reserved under art. 4 EU Directive 2019/790.">
   <dc:creator><rdf:Seq><rdf:li>{e(AUTHOR)}</rdf:li></rdf:Seq></dc:creator>
   <dc:rights><rdf:Alt><rdf:li xml:lang="x-default">{e(NOTICE)}</rdf:li></rdf:Alt></dc:rights>
   <xmpRights:UsageTerms><rdf:Alt><rdf:li xml:lang="x-default">All rights reserved. Licensing: {e(site['url'])}/about</rdf:li></rdf:Alt></xmpRights:UsageTerms>
   <plus:Licensor><rdf:Seq><rdf:li rdf:parseType="Resource"><plus:LicensorName>{e(AUTHOR)}</plus:LicensorName><plus:LicensorURL>{e(site['url'])}/about</plus:LicensorURL></rdf:li></rdf:Seq></plus:Licensor>
  </rdf:Description>
 </rdf:RDF>
</x:xmpmeta>
<?xpacket end="w"?>""".encode()


EXIF_FILE, XMP_FILE = CACHE / "copyright.exif", CACHE / "copyright.xmp"
EXIF_FILE.write_bytes(exif_bytes())
XMP_FILE.write_bytes(xmp_bytes())
META_STAMP = hashlib.sha1(EXIF_FILE.read_bytes() + XMP_FILE.read_bytes()).hexdigest()[:12]
stamp_file = CACHE / "meta_stamp"
META_CHANGED = not stamp_file.exists() or stamp_file.read_text() != META_STAMP


def stamp(path):
    """Inscrit le copyright (EXIF + XMP) dans un fichier WebP."""
    tmp = path.with_suffix(".tmp.webp")
    for kind, f in (("exif", EXIF_FILE), ("xmp", XMP_FILE)):
        r = subprocess.run(["webpmux", "-set", kind, str(f), str(path), "-o", str(tmp)], capture_output=True, text=True)
        if r.returncode:
            warnings.append(f"Métadonnées non inscrites : {path} ({r.stderr.strip()})")
            tmp.unlink(missing_ok=True)
            return
        tmp.replace(path)


def convert(item):
    dest, (src, width, orig_w) = item
    if dest.exists() and dest.stat().st_mtime >= src.stat().st_mtime:
        if META_CHANGED:
            stamp(dest)
        return False
    dest.parent.mkdir(parents=True, exist_ok=True)
    q = QUALITY_SMALL if width <= 800 else QUALITY_LARGE
    cmd = ["cwebp", "-quiet", "-q", str(q), "-m", "6", "-metadata", "icc", "-sharp_yuv"]
    if width < orig_w:
        cmd += ["-resize", str(width), "0"]
    src_path = src
    if src.suffix.lower() == ".gif":
        src_path = CACHE / (src.stem + ".png")
        subprocess.run(["sips", "-s", "format", "png", str(src), "--out", str(src_path)], capture_output=True)
    r = subprocess.run(cmd + [str(src_path), "-o", str(dest)], capture_output=True, text=True)
    if r.returncode:
        warnings.append(f"Conversion impossible : {src} ({r.stderr.strip()})")
        return True
    stamp(dest)
    return True


# ---------------------------------------------------------------- layout

ICON_IG = '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="5" fill="none" stroke="currentColor" stroke-width="2"/><circle cx="12" cy="12" r="4" fill="none" stroke="currentColor" stroke-width="2"/><circle cx="17.5" cy="6.5" r="1.3" fill="currentColor"/></svg>'
ICON_LI = '<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M20.45 20.45h-3.56v-5.57c0-1.33-.02-3.04-1.85-3.04-1.85 0-2.14 1.45-2.14 2.94v5.67H9.35V9h3.41v1.56h.05c.48-.9 1.64-1.85 3.37-1.85 3.6 0 4.27 2.37 4.27 5.46v6.28zM5.34 7.43a2.06 2.06 0 1 1 0-4.13 2.06 2.06 0 0 1 0 4.13zM7.12 20.45H3.56V9h3.56v11.45zM22.22 0H1.77C.79 0 0 .77 0 1.73v20.54C0 23.23.79 24 1.77 24h20.45c.98 0 1.78-.77 1.78-1.73V1.73C24 .77 23.2 0 22.22 0z"/></svg>'
ICON_BE = '<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M22 7h-7V5h7v2zm1.73 10c-.44 1.3-2.03 3-5.11 3-3.08 0-5.57-1.73-5.57-5.69 0-3.92 2.33-5.94 5.48-5.94 3.09 0 4.98 1.79 5.39 4.44.08.51.11 1.19.1 2.14h-8.04c.13 3.21 3.49 3.31 4.6 2.05h3.15zm-7.69-4h4.97c-.1-1.55-1.13-2.22-2.48-2.22-1.48 0-2.29.77-2.49 2.22zM6.17 20.98H0V3.02h6.64c5.23.08 5.33 5.2 2.6 6.6 3.31 1.2 3.42 11.36-3.07 11.36zM3 10h3.43c2.4 0 2.78-3-.3-3H3v3zm3.25 3H3v5h3.2c2.93 0 2.75-5-.05-5z"/></svg>'
ICON_YT = '<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M22 8.2a3 3 0 0 0-2.1-2.1C18 5.6 12 5.6 12 5.6s-6 0-7.9.5A3 3 0 0 0 2 8.2 31 31 0 0 0 1.6 12 31 31 0 0 0 2 15.8a3 3 0 0 0 2.1 2.1c1.9.5 7.9.5 7.9.5s6 0 7.9-.5a3 3 0 0 0 2.1-2.1c.3-1.2.4-2.5.4-3.8s-.1-2.6-.4-3.8zM10 15V9l5.2 3L10 15z"/></svg>'

css = (ASSETS / "site.css").read_text()
js_bytes = (ASSETS / "site.js").read_bytes()
js_version = hashlib.sha1(js_bytes).hexdigest()[:8]


def nav(active):
    def link(href, label, key):
        cur = ' aria-current="page"' if key == active else ""
        return f'<a href="{href}"{cur}>{label}</a>'
    return f"""<header class="site-header">
  <a class="logo" href="/"><span class="logo-name">{esc(site['name'])}</span><span class="logo-sub">{esc(site['surname'])}</span><span class="logo-uni">{esc(site.get('universe', ''))}</span></a>
  <button class="menu-toggle" aria-expanded="false" aria-controls="site-nav" aria-label="Menu"><span></span><span></span></button>
  <nav id="site-nav" class="site-nav">
    <div class="nav-galleries">{link('/travel', 'travels', 'travels')}{link('/rave', 'raves', 'raves')}</div>
    <div class="nav-pages">{link('/shop', 'prints', 'shop')}{link('/about', 'bio &amp; contact', 'about')}</div>
    <div class="nav-social"><a href="{site['instagram']}" aria-label="Instagram" rel="noopener">{ICON_IG}</a><a href="{site['youtube']}" aria-label="YouTube" rel="noopener">{ICON_YT}</a><a href="{site['linkedin']}" aria-label="LinkedIn" rel="noopener">{ICON_LI}</a><a href="{site['behance']}" aria-label="Behance" rel="noopener">{ICON_BE}</a></div>
  </nav>
</header>"""


def relativize(doc, depth):
    """Liens relatifs : le site marche à la racine du domaine comme dans un sous-dossier
    (adresse de test GitHub ...github.io/portfolio/) ou ouvert en local."""
    prefix = "../" * depth or "./"
    doc = re.sub(r'((?:href|src|srcset|data-srcset)=")/(?!/)', lambda m: m.group(1) + prefix, doc)
    doc = doc.replace(", /img/", f", {prefix}img/").replace("url(/assets/", f"url({prefix}assets/")
    return doc


def page(path, title, body, active="", description="", og_image=""):
    full_title = f"{site['name']} {site['surname']}" + (f" - {title}" if title else "")
    description = description or f"{site['name']} {site['surname']}, photographer and VJ."
    og = f'<meta property="og:image" content="{site["url"]}{og_image}">' if og_image else ""
    year = datetime.date.today().year
    # Licence de chaque image, lue par Google Images (badge "Licensable")
    graph = [{"@type": "ImageObject", "contentUrl": site["url"] + u, "name": a or AUTHOR,
              "creator": {"@type": "Person", "name": AUTHOR}, "creditText": AUTHOR,
              "copyrightNotice": NOTICE, "copyrightHolder": {"@type": "Person", "name": AUTHOR},
              "license": LEGAL_URL, "acquireLicensePage": site["url"] + "/about"}
             for u, a in PAGE_IMAGES.items()]
    PAGE_IMAGES.clear()
    ld = ('<script type="application/ld+json">' + json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False).replace("</", "<\\/") + "</script>") if graph else ""
    doc = f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(full_title)}</title>
<meta name="description" content="{esc(description)}">
<meta name="author" content="{esc(AUTHOR)}">
<meta name="copyright" content="{esc(NOTICE)}">
<meta name="robots" content="noai, noimageai, max-image-preview:large">
<meta name="tdm-reservation" content="1">
<link rel="license" href="/legal">
<link rel="canonical" href="{site['url']}{path}">
<meta property="og:type" content="website">
<meta property="og:title" content="{esc(full_title)}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:url" content="{site['url']}{path}">
{og}
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="preload" href="/assets/fonts/jost-latin.woff2" as="font" type="font/woff2" crossorigin>
<style>{css}</style>
<script src="/assets/site.js?v={js_version}" defer></script>
{ld}
</head>
<body>
<div class="shell">
{nav(active)}
<main class="content">
{body}
</main>
</div>
<footer class="site-footer"><a href="#" class="back-top">↑ Back to top</a><span>© {site['since']}–{year} {esc(AUTHOR)} · Tous droits réservés / All rights reserved · <a href="/legal">Mentions légales &amp; copyright / Legal notice</a></span></footer>
</body>
</html>
"""
    if path != "/404":
        doc = relativize(doc, 0 if path == "/" else path.strip("/").count("/") + 1)
    dest = OUT / path.strip("/") / "index.html" if path != "/404" else OUT / "404.html"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(doc)
    if path not in ("/404",):
        sitemap.append(path)


sitemap = []

# ---------------------------------------------------------------- pages

def covers(category):
    items = [p for p in projects if p["category"] == category]
    cards = []
    for i, p in enumerate(items):
        cards.append(f"""<a class="cover" href="/{p['slug']}">
  <div class="cover-img">{img(p['cover'], '(max-width: 600px) 100vw, (max-width: 900px) 50vw, 560px', p['title'], eager=i < 2) if p.get('cover') else ''}</div>
  <div class="cover-text"><h2>{esc(p['title'])}</h2><p>{esc(p['description'])}</p>{f'<p class="en" lang="en">{esc(p["description_en"])}</p>' if p.get("description_en") else ''}</div>
</a>""")
    return '<section class="covers">' + "\n".join(cards) + "</section>"


def print_card(pr):
    return f"""<article class="print">
  <a href="{pr['url']}" target="_blank" rel="noopener" class="print-img">{img(pr['image'], '(max-width: 600px) 100vw, (max-width: 1200px) 50vw, 400px', pr['title'])}</a>
  <h3>{esc(pr['title'])}</h3><p class="place">{esc(pr['place'])}</p>
  <a class="btn" href="{pr['url']}" target="_blank" rel="noopener">{btn_label("Commander un tirage", "Order a print")} <span aria-hidden="true">↗</span></a>
</article>"""


def gallery(images, title):
    items = []
    for rel in images:
        if not (PHOTOS / rel).exists():
            warnings.append(f"Photo manquante : photos/{rel}")
            continue
        w, h = dims(rel)
        ratio = w / h
        items.append(
            f'<a class="g-item" {lb_attrs(rel)} style="flex-grow:{ratio * 100:.1f};flex-basis:{ratio * 200:.0f}px">'
            f'<i style="padding-bottom:{h / w * 100:.2f}%"></i>'
            f'{img(rel, "(max-width: 600px) 100vw, 400px", title)}</a>')
    return '<div class="gallery">' + "".join(items) + '<span class="g-fill"></span></div>'


def video_thumb(src, title):
    """Télécharge une fois la miniature YouTube/Vimeo dans photos/_video/."""
    m_yt = re.search(r"youtube(?:-nocookie)?\.com/embed/([\w-]+)", src)
    m_vi = re.search(r"player\.vimeo\.com/video/(\d+)", src)
    if not (m_yt or m_vi):
        return None
    vid = (m_yt or m_vi).group(1)
    rel = f"_video/{vid}.jpg"
    dest = PHOTOS / rel
    missing = PHOTOS / "_video" / f"{vid}.missing"
    if dest.exists():
        return rel
    if missing.exists():
        warnings.append(f"Vidéo introuvable (supprimée ou privée) : {title}")
        return None
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        if m_yt:
            url = f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
        else:
            meta = json.loads(urlopen(f"https://vimeo.com/api/oembed.json?url=https://vimeo.com/{vid}&width=1280", timeout=20).read())
            url = meta["thumbnail_url"]
        dest.write_bytes(urlopen(url, timeout=20).read())
        return rel
    except HTTPError as e:
        if e.code == 404:
            missing.touch()
            warnings.append(f"Vidéo introuvable (supprimée ou privée) : {title}")
        return None
    except (URLError, OSError):
        return None  # hors ligne : on réessaiera au prochain build


def video(b, title):
    ratio = b.get("ratio", 56.25)
    src = b["src"]
    if b.get("adobe_hosted"):
        warnings.append(f"Vidéo hébergée chez Adobe (à remettre sur YouTube) : {title}")
    style = f"padding-bottom:{ratio}%"
    if ratio > 100:  # portrait video: limit width
        style += f";max-width:{min(420, 100 * 450 / ratio * 1.0):.0f}px"
    src = src.replace("www.youtube.com/embed/", "www.youtube-nocookie.com/embed/")
    thumb = video_thumb(src, title)
    poster = img(thumb, "(max-width: 900px) 100vw, 1000px", "", cls="poster") if thumb else ""
    return (f'<div class="video-wrap"><div class="video" data-src="{esc(src)}" style="{style}">'
            f'<button type="button" aria-label="Lire la vidéo : {esc(title)}">{poster}<span class="play"></span></button></div></div>')


def link_collectives(text):
    """Relie les noms des collectifs à leur Instagram (texte sans lien existant)."""
    for name, key in (("Khaos Techniks", "khaos_techniks"), ("Wird Crow", "wird_crow")):
        if site.get(key):
            text = re.sub(rf"\b{name}\b", f'<a href="{site[key]}" target="_blank" rel="noopener">{name}</a>', text)
    return text


def btn_label(fr, en=""):
    """Libellé de bouton : français sur une ligne, anglais en dessous."""
    if not en and " / " in fr:
        fr, en = fr.split(" / ", 1)
    sub = f'<span class="btn-en" lang="en">{esc(en)}</span>' if en else ""
    return f'<span class="btn-txt"><span>{esc(fr)}</span>{sub}</span>'


def project_page(p):
    parts = [f'<header class="project-head"><h1>{esc(p["title"])}</h1>'
             f'<p class="lede">{link_collectives(esc(p["description"]))}</p>'
             + (f'<p class="lede en" lang="en">{link_collectives(esc(p["description_en"]))}</p>' if p.get("description_en") else "")
             + '</header>']
    first_img = True
    for b in p["blocks"]:
        t = b["type"]
        if t == "image":
            r = b["src"]
            if (PHOTOS / r).exists():
                parts.append(f'<figure class="single"><a {lb_attrs(r)}>{img(r, "(max-width: 900px) 100vw, 1000px", p["title"], eager=first_img)}</a></figure>')
            first_img = False
        elif t == "gallery":
            parts.append(gallery(b["images"], p["title"]))
            first_img = False
        elif t == "text":
            parts.append(f'<div class="prose">{b["html"]}</div>')
        elif t == "button":
            parts.append(f'<p class="btn-row"><a class="btn" href="{esc(b["url"])}" target="_blank" rel="noopener">{btn_label(b["label"])} <span aria-hidden="true">↗</span></a></p>')
        elif t == "video":
            parts.append(video(b, p["title"]))
    related = [pr for pr in prints if pr.get("series") == p["slug"]]
    if related:
        parts.append('<section class="series-prints"><h2>Tirages disponibles <span>Prints available</span></h2>'
                     '<div class="prints">' + "".join(print_card(pr) for pr in related) + "</div></section>")
    siblings = [q for q in projects if q["category"] == p["category"]]
    i = siblings.index(p)
    prev_p, next_p = siblings[i - 1], siblings[(i + 1) % len(siblings)]
    parts.append(f'<nav class="pager"><a href="/{prev_p["slug"]}">← {esc(prev_p["title"])}</a>'
                 f'<a href="/{next_p["slug"]}">{esc(next_p["title"])} →</a></nav>')
    og = largest(p["cover"]) if p.get("cover") else ""
    page(f"/{p['slug']}", p["title"], "\n".join(parts), p["category"], p["description"], og)


def about_page():
    a = site["about"]
    key = site.get("contact_form_key", "")
    if not key:
        warnings.append("Formulaire de contact inactif : renseigne \"contact_form_key\" (Web3Forms) dans content/site.json")
    status = "" if key else "Le formulaire sera actif très bientôt. En attendant, écrivez-moi sur Instagram. / The form will be live very soon. Meanwhile, message me on Instagram."
    body = f"""<section class="about">
  <figure>{img(a['photo'], '(max-width: 1000px) 100vw, 440px', 'Portrait de ' + AUTHOR, eager=True)}<figcaption>{a['photo_credit']}</figcaption></figure>
  <div class="prose">{a['html']}
    <div class="crews">
      <a class="crow" href="{site.get('wird_crow', '#')}" target="_blank" rel="noopener" title="Wird Crow sur Instagram">{img(a['logo'], '120px', 'Wird Crow')}</a>
      {f'<a class="crow" href="{site.get("khaos_techniks", "#")}" target="_blank" rel="noopener" title="Khaos Techniks sur Instagram">{img(a["logo_khaos"], "120px", "Khaos Techniks")}</a>' if a.get('logo_khaos') else ''}
    </div>
  </div>
</section>

<section class="contact" id="contact">
  <div class="contact-intro">
    <h2>Contact</h2>
    <p>Une question, un projet, une demande de licence ou un souci avec une commande ? Écrivez-moi, je réponds rapidement.</p>
    <p lang="en" class="en">A question, a project, a licensing request or an issue with an order? Drop me a line.</p>
    <div class="social-btns">
      <a class="btn btn-ghost" href="{site['instagram']}" target="_blank" rel="noopener">{ICON_IG}<span>Instagram</span></a>
      <a class="btn btn-ghost" href="{site['youtube']}" target="_blank" rel="noopener">{ICON_YT}<span>YouTube</span></a>
      <a class="btn btn-ghost" href="{site['linkedin']}" target="_blank" rel="noopener">{ICON_LI}<span>LinkedIn</span></a>
      <a class="btn btn-ghost" href="{site['behance']}" target="_blank" rel="noopener">{ICON_BE}<span>Behance</span></a>
    </div>
  </div>
  <form class="contact-form" action="https://api.web3forms.com/submit" method="POST"{'' if key else ' data-inactive'}>
    <input type="hidden" name="access_key" value="{esc(key)}">
    <input type="hidden" name="subject" value="Nouveau message depuis kaourantinlebreton.com">
    <input type="hidden" name="from_name" value="Site {esc(AUTHOR)}">
    <input type="checkbox" name="botcheck" class="hp" tabindex="-1" autocomplete="off" aria-hidden="true">
    <label>Nom / Name<input type="text" name="name" required autocomplete="name" maxlength="120"></label>
    <label>E-mail<input type="email" name="email" required autocomplete="email" maxlength="200"></label>
    <label>Message<textarea name="message" rows="7" required maxlength="5000"></textarea></label>
    <button class="btn" type="submit"{'' if key else ' disabled'}>Envoyer / Send</button>
    <p class="form-status" role="status" aria-live="polite">{status}</p>
  </form>
</section>"""
    page("/about", "bio & contact", body, "about", "Photographer and VJ originaire de Bretagne. Contact, licences et commandes.")


def legal_page():
    who = esc(AUTHOR)
    if site.get("legal_name"):
        who += f" ({esc(site['legal_name'])})"
    siret = f"<br>SIRET : {esc(site['siret'])}" if site.get("siret") else ""
    year = datetime.date.today().year
    body = f"""<header class="project-head"><h1>Mentions légales &amp; copyright</h1></header>
<div class="prose legal">
<h2>Éditeur</h2>
<p>Ce site est édité par {who}, photographe.{siret}<br>Contact : <a href="/about">page bio &amp; contact</a>.</p>
<h2>Hébergement</h2>
<p>GitHub, Inc. (GitHub Pages), 88 Colin P. Kelly Jr. Street, San Francisco, CA 94107, États-Unis — <a href="https://github.com">github.com</a>.</p>

<h2>Propriété intellectuelle</h2>
<p>L'ensemble des photographies, vidéos, textes et éléments graphiques de ce site sont l'œuvre exclusive de {esc(AUTHOR)}, sauf mention contraire, et sont protégés par le Code de la propriété intellectuelle (articles L.111-1 et suivants) ainsi que par les conventions internationales sur le droit d'auteur, notamment la Convention de Berne, applicable dans plus de 180 pays.</p>
<p><strong>© {site['since']}–{year} {esc(AUTHOR)}. Tous droits réservés.</strong> Toute reproduction, représentation, adaptation, diffusion ou exploitation, totale ou partielle, par quelque procédé que ce soit et sur quelque support que ce soit (sites web, réseaux sociaux, impression, publicité, produits dérivés, NFT…), sans autorisation écrite et préalable de l'auteur est interdite et constitue une contrefaçon sanctionnée par les articles L.335-2 et suivants du Code de la propriété intellectuelle.</p>
<p>La consultation de ce site ne confère aucun droit d'utilisation. Le partage d'un lien vers une page de ce site est bienvenu ; toute republication d'une image, même créditée, nécessite une autorisation.</p>

<h2>Intelligence artificielle et fouille de données</h2>
<p>Conformément à l'article L.122-5-3 du Code de la propriété intellectuelle et à l'article 4 de la directive (UE) 2019/790, l'auteur <strong>s'oppose expressément</strong> à toute fouille de textes et de données (« text and data mining ») portant sur le contenu de ce site, y compris pour l'entraînement, le développement, l'évaluation ou l'amélioration de systèmes d'intelligence artificielle, générative ou non, ainsi qu'à toute collecte automatisée de ses images. Cette réserve est exprimée de manière lisible par machine : fichier <a href="/robots.txt">robots.txt</a>, protocole <a href="/.well-known/tdmrep.json">TDMRep</a>, balises <code>noai</code> et métadonnées IPTC « Data Mining » inscrites dans chaque image.</p>
<p>Les fournisseurs de modèles d'IA à usage général mis sur le marché de l'Union européenne sont tenus de respecter cette réserve, où que l'entraînement ait lieu (règlement (UE) 2024/1689, article 53).</p>

<h2>Licences et autorisations</h2>
<p>Pour toute demande d'utilisation (presse, édition, usage commercial ou éditorial), écrivez-moi via la <a href="/about">page contact</a>. L'achat d'un tirage auprès de Fine Art America ne confère aucun droit de reproduction.</p>

<h2>Utilisation non autorisée</h2>
<p>Si vous constatez l'utilisation d'une de mes images sans autorisation, merci de me le signaler via la <a href="/about">page contact</a>.</p>

<h2>Données personnelles et cookies</h2>
<p>Ce site ne dépose aucun cookie et n'utilise aucun outil de mesure d'audience. Les messages envoyés via le formulaire de contact sont transmis par le service Web3Forms à la boîte mail de l'auteur, uniquement pour y répondre ; ils ne sont ni conservés sur ce site ni utilisés à d'autres fins. Les vidéos YouTube ne sont chargées que lorsque vous cliquez dessus, en mode « confidentialité renforcée » (youtube-nocookie.com) ; YouTube applique alors sa propre politique de confidentialité. Les liens « Commander un tirage » mènent vers Fine Art America, qui gère les commandes et les données associées.</p>

<hr>
<div lang="en" class="en">
<h2>Copyright notice</h2>
<p><strong>© {site['since']}–{year} {esc(AUTHOR)}. All rights reserved.</strong> All photographs, videos, texts and graphics on this website are the exclusive work of {esc(AUTHOR)} and are protected by French copyright law and international treaties, including the Berne Convention. No reproduction, display, distribution, adaptation or any other use, in whole or in part, in any medium, is permitted without prior written permission. Viewing this website grants no licence.</p>
<h2>No AI training / text and data mining</h2>
<p>Pursuant to Article 4(3) of Directive (EU) 2019/790, the author expressly reserves all rights regarding text and data mining of this website's content, including for training, developing or improving any artificial intelligence or machine learning system, and prohibits automated collection of its images. This reservation is expressed in machine-readable form (robots.txt, TDMRep, <code>noai</code> meta tags and IPTC Data Mining metadata embedded in every image). Providers of general-purpose AI models placed on the EU market must comply with it (Regulation (EU) 2024/1689, Article 53).</p>
<h2>Licensing &amp; infringement</h2>
<p>For licensing requests or to report unauthorised use, please get in touch via the <a href="/about">contact page</a>. Purchasing a print from Fine Art America does not grant any reproduction rights.</p>
<p>Hosting: GitHub, Inc. (GitHub Pages), 88 Colin P. Kelly Jr. Street, San Francisco, CA 94107, USA.</p>
</div>
</div>"""
    page("/legal", "Mentions légales & copyright", body, "", "Mentions légales, copyright et réserve de droits (IA) du site de " + AUTHOR + ".")


def shop_page():
    body = f"""<header class="project-head"><h1>Prints</h1><div class="lede prose">{site['shop_intro']}</div></header>
<div class="prints prints-all">{''.join(print_card(pr) for pr in prints)}</div>
<p class="btn-row center"><a class="btn btn-ghost" href="{site['fineartamerica']}" target="_blank" rel="noopener">Toute la boutique sur Fine Art America ↗</a></p>"""
    og = largest(prints[0]["image"]) if prints else ""
    page("/shop", "prints", body, "shop", "Tirages d'art de Kaourantin Le Breton, imprimés et livrés par Fine Art America.", og)


# ---------------------------------------------------------------- build

def main():
    if shutil.which("cwebp") is None:
        sys.exit("cwebp introuvable : installez-le avec  brew install webp")
    for f in OUT.glob("**/*.html"):
        f.unlink()
    travel_cover = next((p for p in projects if p["category"] == "travels"), None)
    og_home = largest(travel_cover["cover"]) if travel_cover and travel_cover.get("cover") else ""
    page("/", "", covers("travels"), "travels", og_image=og_home)
    page("/travel", "travels", covers("travels"), "travels", og_image=og_home)
    page("/rave", "raves", covers("raves"), "raves")
    for p in projects:
        project_page(p)
    shop_page()
    about_page()
    legal_page()
    page("/404", "Page introuvable", '<div class="notfound"><h1>404</h1><p>Cette page n\'existe pas (ou plus).</p><p class="en" lang="en">This page doesn\'t exist (anymore).</p><p><a class="btn" href="/">Retour à l\'accueil / Back home</a></p></div>')

    # static files
    shutil.copytree(ASSETS, OUT / "assets", dirs_exist_ok=True, ignore=shutil.ignore_patterns("site.css"))
    shutil.copytree(ASSETS / "static", OUT, dirs_exist_ok=True)
    shutil.rmtree(OUT / "assets" / "static", ignore_errors=True)
    (OUT / "_headers").unlink(missing_ok=True)
    cname = OUT / "CNAME"
    if site.get("domain_live"):
        cname.write_text(site["url"].split("://")[1] + "\n")
    else:
        cname.unlink(missing_ok=True)  # phase de test sur l'adresse github.io
    urls = "\n".join(f"  <url><loc>{site['url']}{'' if u == '/' else u}</loc></url>" for u in sitemap)
    (OUT / "sitemap.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}\n</urlset>\n')

    # images
    print(f"{len(sitemap)} pages générées. Images : {len(jobs)} fichiers WebP à vérifier...", flush=True)
    with ThreadPoolExecutor(max_workers=os.cpu_count() or 4) as pool:
        done = sum(pool.map(convert, jobs.items()))
    print(f"  {done} images converties, {len(jobs) - done} déjà à jour.")
    # remove stale images
    wanted = set(jobs)
    for f in (OUT / "img").glob("**/*.webp"):
        if f not in wanted:
            f.unlink()
    dims_file.write_text(json.dumps(dims_cache))
    stamp_file.write_text(META_STAMP)

    size = sum(f.stat().st_size for f in OUT.glob("**/*") if f.is_file())
    print(f"Site prêt dans docs/ ({size / 1e6:.0f} Mo).")
    for w in sorted(set(warnings)):
        print("  ⚠", w)


if __name__ == "__main__":
    main()
