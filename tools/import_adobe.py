#!/usr/bin/env python3
"""Import unique : récupère le contenu du site Adobe Portfolio actuel.

Crée content/projects/<slug>.json et télécharge les photos dans photos/<slug>/.
A lancer une seule fois, avant de fermer le compte Adobe.

    python3 tools/import_adobe.py
"""
import html
import json
import re
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BASE = "https://kaourantinlebreton.com"
ROOT = Path(__file__).resolve().parent.parent
CONTENT = ROOT / "content" / "projects"
PHOTOS = ROOT / "photos"
UA = {"User-Agent": "Mozilla/5.0 (portfolio migration)"}


def get(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def largest(srcset):
    """Return the URL with the largest width descriptor in a srcset."""
    best, best_w = None, -1
    for part in srcset.split(","):
        part = part.strip()
        if not part:
            continue
        bits = part.split()
        url = bits[0]
        w = int(bits[1][:-1]) if len(bits) > 1 and bits[1].endswith("w") else 0
        if w > best_w:
            best, best_w = url, w
    return html.unescape(best) if best else None


def clean_html(s):
    s = re.sub(r"\s(style|class|data-[\w-]+)=\"[^\"]*\"", "", s)
    s = re.sub(r"<(/?)span[^>]*>", "", s)
    s = s.replace("​", "")
    s = re.sub(r"<div>\s*<br\s*/?>\s*</div>", "", s)
    s = re.sub(r"<div>", "<p>", s)
    s = re.sub(r"</div>", "</p>", s)
    s = re.sub(r"(<p>\s*</p>)+", "", s)
    return s.strip()


def listing(path):
    """Projects of a gallery page, in order, with their cover image."""
    page = get(BASE + path).decode()
    out = []
    for m in re.finditer(r'<a class="project-cover[^"]*" href="(/[^"#]+)".*?</a>', page, re.S):
        block = m.group(0)
        cover = re.search(r'data-src="([^"]+)"', block)
        out.append({"slug": m.group(1).strip("/"), "cover": html.unescape(cover.group(1)) if cover else None})
    return out


def parse_project(slug):
    page = get(f"{BASE}/{slug}").decode()
    title = re.search(r'<h1 class="title[^"]*">(.*?)</h1>', page, re.S)
    desc = re.search(r'<p class="description">(.*?)</p>', page, re.S)
    blocks = []
    starts = sorted({m.start() for m in re.finditer(r'<div class="[^"]*project-module module ', page)})
    end = page.find('class="back-to-top"')
    for i, s in enumerate(starts):
        chunk = page[s: starts[i + 1] if i + 1 < len(starts) else end]
        kind = re.search(r"project-module-(\w+)", chunk).group(1)
        if kind == "image":
            ss = re.search(r'data-srcset="([^"]+)"', chunk)
            if ss:
                blocks.append({"type": "image", "src": largest(ss.group(1))})
        elif kind == "media_collection":
            imgs = [largest(m.group(1)) for m in re.finditer(r'<img\s+class="grid__item-image[^>]*?data-srcset="([^"]+)"', chunk, re.S)]
            blocks.append({"type": "gallery", "images": imgs})
        elif kind == "text":
            t = re.search(r'<div class="rich-text[^"]*">(.*)</div>\s*</div>', chunk, re.S)
            if t:
                body = clean_html(t.group(1))
                if re.sub(r"<[^>]+>|\s", "", body):
                    blocks.append({"type": "text", "html": body})
        elif kind == "button":
            a = re.search(r'<a href="([^"]+)"[^>]*>(.*?)</a>', chunk, re.S)
            if a:
                blocks.append({"type": "button", "url": html.unescape(a.group(1)), "label": html.unescape(a.group(2)).strip()})
        elif kind in ("embed", "video"):
            f = re.search(r'<iframe[^>]*src="([^"]+)"', chunk)
            if f:
                src = html.unescape(f.group(1))
                b = {"type": "video", "src": src}
                ratio = re.search(r"padding-bottom:\s*([\d.]+)%", chunk)
                if ratio:
                    b["ratio"] = float(ratio.group(1))
                if "adobe.io" in src or "behance" in src:
                    b["adobe_hosted"] = True
                blocks.append(b)
    return {
        "title": html.unescape(title.group(1)).strip() if title else slug,
        "description": html.unescape(re.sub(r"<[^>]+>", "", desc.group(1))).strip() if desc else "",
        "blocks": blocks,
    }


def ext_of(url):
    m = re.search(r"\.(jpe?g|png|gif|webp)(\?|$)", url, re.I)
    return "." + (m.group(1).lower().replace("jpeg", "jpg") if m else "jpg")


def download(job):
    url, dest = job
    if dest.exists() and dest.stat().st_size > 0:
        return 0
    dest.parent.mkdir(parents=True, exist_ok=True)
    data = get(url)
    dest.write_bytes(data)
    return len(data)


def main():
    CONTENT.mkdir(parents=True, exist_ok=True)
    jobs = []
    for category, path in (("travels", "/travel"), ("raves", "/rave")):
        for order, item in enumerate(listing(path)):
            slug = item["slug"]
            print(f"[{category}] {slug}", flush=True)
            proj = parse_project(slug)
            proj["category"] = category
            proj["order"] = order
            n = 0

            def local(url):
                nonlocal n
                n += 1
                name = f"{n:03d}{ext_of(url)}"
                jobs.append((url, PHOTOS / slug / name))
                return f"{slug}/{name}"

            if item["cover"]:
                name = f"cover{ext_of(item['cover'])}"
                jobs.append((item["cover"], PHOTOS / slug / name))
                proj["cover"] = f"{slug}/{name}"
            for b in proj["blocks"]:
                if b["type"] == "image":
                    b["src"] = local(b["src"])
                elif b["type"] == "gallery":
                    b["images"] = [local(u) for u in b["images"]]
            (CONTENT / f"{slug}.json").write_text(json.dumps(proj, ensure_ascii=False, indent=2) + "\n")

    print(f"\nTéléchargement de {len(jobs)} images...", flush=True)
    total = 0
    with ThreadPoolExecutor(max_workers=8) as pool:
        for i, size in enumerate(pool.map(download, jobs), 1):
            total += size
            if i % 50 == 0:
                print(f"  {i}/{len(jobs)} ({total / 1e6:.0f} Mo)", flush=True)
    print(f"Terminé : {len(jobs)} images, {total / 1e6:.0f} Mo téléchargés.")


if __name__ == "__main__":
    sys.exit(main())
