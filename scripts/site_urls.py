"""Finalize MyST's static HTML using the public GitHub Pages URLs."""
import re
from pathlib import Path
from shutil import copyfile, copytree
from urllib.parse import quote
from xml.etree import ElementTree as ET

docs = Path(__file__).resolve().parents[1] / "docs"
output = docs / "_build" / "html"
origin = "https://piyushsao.org"
base = f"{origin}/neumanOpt/"

# Jupyter Book moved the standalone poster files from build/ to _public/.
# Keep existing links working, but only list the current files in the sitemap.
previous = {
    "index": "build/index-51e47309cb0a78cc89e69edef684bd79.html",
    "print": "build/print-c134f5ea317ec0230041b98ced4b6795.html",
    "svg-gallery": "build/svg-gallery-6c2966834e364a3387b42f83232fed13.html",
}
aliases = {}
for name, old in previous.items():
    current = list((output / "_public").glob(f"{name}-*.html"))
    if current:
        if len(current) != 1:
            raise ValueError(f"Ambiguous poster URL for {name}. Rebuild in a clean directory.")
        aliases[output / old] = current[0]
    elif not (output / old).is_file():
        raise ValueError(f"Missing poster HTML for {name}")

# MyST prerenders on a local origin and embeds it in its client routing data.
def public_origin(text):
    return re.sub(r'http://(?:pre\.render|localhost:\d+)(?=\\?")', origin, text)


# MyST updates the title without loading another document for internal links.
# The static tags below work without JavaScript. Keep them in sync after navigation.
navigation = """<script>
new MutationObserver(() => {
  const canonical = document.querySelector("link[rel=canonical]");
  const social = document.querySelector("meta[property='og:url']");
  if (!canonical || !social) return;
  const path = location.pathname.replace(/index[.]html$/, "");
  const url = new URL(path.endsWith("/") ? path : path + "/", canonical.href);
  canonical.href = social.content = url.href;
}).observe(document.head, {childList: true, subtree: true});
</script>"""

sitemap = ET.Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
for page in sorted(output.rglob("*.html")):
    if page in aliases:
        continue
    path = page.relative_to(output).as_posix()
    if page.name == "index.html":
        path = path.removesuffix("index.html")
    url = base + quote(path)
    html = public_origin(page.read_text(encoding="utf-8"))
    head, end, body = html.partition("</head>")
    if not end:
        raise ValueError(f"Missing </head> in {page}")
    tags = {
        'rel="canonical"': f'<link rel="canonical" href="{url}">',
        'property="og:url"': f'<meta property="og:url" content="{url}">',
    }
    for key, tag in tags.items():
        if key not in head:
            head += tag
        elif head.count(key) != 1 or tag not in head:
            raise ValueError(f"Conflicting {key} in {page}")
    if page.name == "index.html" and navigation not in head:
        head += navigation
    page.write_text(head + end + body, encoding="utf-8")
    ET.SubElement(ET.SubElement(sitemap, "url"), "loc").text = url

for data in output.glob("*.json"):
    text = data.read_text(encoding="utf-8")
    if public_origin(text) != text:
        data.write_text(public_origin(text), encoding="utf-8")

for old, current in aliases.items():
    old.parent.mkdir(exist_ok=True)
    copyfile(current, old)

# The gallery loads relative SVG files which MyST doesn't discover.
for gallery in output.rglob("svg-gallery-*.html"):
    copytree(docs / "_static/poster/svg", gallery.parent / "svg", dirs_exist_ok=True)

ET.indent(sitemap)
ET.ElementTree(sitemap).write(output / "sitemap.xml", encoding="utf-8", xml_declaration=True)
(output / "robots.txt").write_text(
    f"User-agent: *\nAllow: /\nSitemap: {base}sitemap.xml\n", encoding="utf-8"
)
