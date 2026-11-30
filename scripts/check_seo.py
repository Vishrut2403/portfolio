#!/usr/bin/env python3
"""Fail the deploy if SEO / GEO / link-preview basics are missing from the built site.

Usage: python3 scripts/check_seo.py [public_dir]   (stdlib only; run after `hugo`)
"""
import json, re, struct, sys
from html.parser import HTMLParser
from pathlib import Path

PAGES = ["index.html", "renders/index.html"]
AI_BOTS = ["GPTBot", "ClaudeBot", "PerplexityBot", "Google-Extended"]


class Head(HTMLParser):
    def __init__(self):
        super().__init__()
        self.meta, self.links, self.ldjson, self.title, self._in, self._svg = {}, {}, [], "", None, 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self._svg += tag == "svg"
        if tag == "meta" and (k := a.get("property") or a.get("name")):
            self.meta[k] = a.get("content", "")
        elif tag == "link" and a.get("rel"):
            self.links[a["rel"]] = a.get("href", "")
        elif tag == "title" and not self._svg and not self.title:   # the page title, not SVG tooltips
            self._in = "title"
        elif tag == "script":
            self._in = "script" if a.get("type") == "application/ld+json" else None

    def handle_data(self, data):
        if self._in == "title":
            self.title += data
        elif self._in == "script":
            self.ldjson.append(data)

    def handle_endtag(self, tag):
        self._svg -= tag == "svg"
        self._in = None


def jpeg_size(path):
    b = path.read_bytes()
    i = 2
    while i < len(b):
        marker, length = b[i + 1], struct.unpack(">H", b[i + 2:i + 4])[0]
        if 0xC0 <= marker <= 0xC3:
            h, w = struct.unpack(">HH", b[i + 5:i + 9])
            return w, h
        i += 2 + length
    return None


def check(pub):
    errs = []
    need = lambda ok, msg: ok or errs.append(msg)
    for page in PAGES:
        h = Head()
        h.feed((pub / page).read_text())
        need(10 <= len(h.title.strip()) <= 60, f"{page}: <title> missing or over 60 chars ({len(h.title.strip())})")
        need(70 <= len(h.meta.get("description", "")) <= 160, f"{page}: description should be 70-160 chars ({len(h.meta.get('description', ''))})")
        need("%!" not in h.meta.get("description", "") + h.title, f"{page}: template formatting error in title/description")
        need("max-image-preview:large" in h.meta.get("robots", ""), f"{page}: robots meta should allow large image previews")
        need(h.links.get("manifest"), f"{page}: missing web app manifest link")
        need(h.links.get("canonical", "").startswith("https://"), f"{page}: canonical must be an absolute https URL")
        for k in ("og:title", "og:description", "og:url", "og:image", "twitter:card", "twitter:image"):
            need(h.meta.get(k), f"{page}: missing {k}")
        need("noindex" not in h.meta.get("robots", ""), f"{page}: real page is marked noindex")
        img = h.meta.get("og:image", "")
        if img:
            local = pub / img.split("://", 1)[-1].split("/", 1)[-1]
            need(local.exists(), f"{page}: og:image file {local} not in build")
            if local.exists() and local.suffix in (".jpg", ".jpeg"):
                need(jpeg_size(local) == (1200, 630), f"{page}: og:image should be 1200x630")
                need(local.stat().st_size < 300_000, f"{page}: og:image over 300 KB (WhatsApp may skip it)")
        try:
            graph = json.loads(h.ldjson[0])["@graph"] if h.ldjson else []
            person = next(n for n in graph if n["@type"] == "Person")
            need(person.get("name") and person.get("sameAs"), f"{page}: Person JSON-LD needs name and sameAs")
            want = "ProfilePage" if page == "index.html" else "ImageGallery"
            need(any(n["@type"] == want for n in graph), f"{page}: JSON-LD missing {want}")
        except Exception as e:
            errs.append(f"{page}: JSON-LD missing or invalid ({e})")
    need('name=robots content="noindex"' in (pub / "404.html").read_text().replace('"robots"', "robots"), "404.html: must be noindex")
    robots = (pub / "robots.txt").read_text()
    need(re.search(r"(?m)^Sitemap: https://\S+sitemap\.xml$", robots), "robots.txt: no absolute Sitemap line")
    for bot in AI_BOTS:
        need(f"User-agent: {bot}" in robots, f"robots.txt: {bot} not listed")
    sitemap = (pub / "sitemap.xml").read_text()
    for page in PAGES:
        url = "/" + page.removesuffix("index.html")
        need(re.search(rf"<loc>https://[^<]+{re.escape(url)}</loc>", sitemap), f"sitemap.xml: {url} missing")
    need("404" not in sitemap, "sitemap.xml: lists the 404 page")
    imgs = re.findall(r"<image:loc>([^<]+)</image:loc>", sitemap)
    need(len(imgs) > 100, f"sitemap.xml: only {len(imgs)} image entries")
    lost = [u for u in imgs if not (pub / u.split("://", 1)[1].split("/", 1)[1]).exists()]
    need(not lost, f"sitemap.xml: {len(lost)} image URLs not in build, e.g. {lost[:2]}")
    man = json.loads((pub / "site.webmanifest").read_text())
    for icon in man.get("icons", []):
        need((pub / icon["src"].lstrip("/")).exists(), f"manifest icon {icon['src']} missing")
    llms = (pub / "llms.txt").read_text()
    need(llms.startswith("# ") and "\n> " in llms, "llms.txt: needs '# Name' and a '> summary' line")
    for section in ("## Projects", "## Open source", "## Links"):
        need(section in llms, f"llms.txt: missing {section}")
    need("{downloads}" not in llms + (pub / "index.html").read_text(), "unfilled {downloads} placeholder")
    return errs


if __name__ == "__main__":
    pub = Path(sys.argv[1] if len(sys.argv) > 1 else "public")
    errs = check(pub)
    for e in errs:
        print(f"SEO check failed: {e}")
    print("SEO/GEO checks passed" if not errs else f"{len(errs)} problem(s)")
    sys.exit(1 if errs else 0)
