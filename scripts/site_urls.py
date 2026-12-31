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

# MyST fingerprints HTML attachments. Publish stable URLs for the poster
# and retain the aliases from the two previous GitHub Pages deployments.
previous = {
    "index": ("51e47309cb0a78cc89e69edef684bd79", "834fa6f44a4b68e2f6e8812a35d37a7e"),
    "print": ("c134f5ea317ec0230041b98ced4b6795", "794e2e7596ddebec2d0137c083bebd81"),
    "svg-gallery": ("6c2966834e364a3387b42f83232fed13", "dfb7ade80392f8107c4ab904fe5019c9"),
}
aliases = {}
for name, (legacy, current) in previous.items():
    stable = output / "poster" / ("interactive.html" if name == "index" else f"{name}.html")
    copyfile(docs / "_static/poster" / f"{name}.html", stable)
    for folder, digest in (("build", legacy), ("_public", current)):
        directory = output / folder
        aliases[directory / f"{name}-{digest}.html"] = stable
        for generated in directory.glob(f"{name}-*.html"):
            aliases[generated] = stable


# Rewrite both prerendered HTML and the client-side navigation data.
def public_urls(text):
    text = re.sub(r'http://(?:pre\.render|localhost:\d+)(?=\\?")', origin, text)
    for alias, stable in aliases.items():
        text = text.replace(
            "/" + alias.relative_to(output).as_posix(),
            "/" + stable.relative_to(output).as_posix(),
        )
    return text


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
    html = public_urls(page.read_text(encoding="utf-8"))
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
    updated = public_urls(text)
    if updated != text:
        data.write_text(updated, encoding="utf-8")

for old, current in aliases.items():
    old.parent.mkdir(exist_ok=True)
    copyfile(current, old)

# The gallery loads relative SVG files which MyST doesn't discover.
for folder in ("poster", "build", "_public"):
    copytree(docs / "_static/poster/svg", output / folder / "svg", dirs_exist_ok=True)

ET.indent(sitemap)
ET.ElementTree(sitemap).write(output / "sitemap.xml", encoding="utf-8", xml_declaration=True)
(output / "robots.txt").write_text(
    f"User-agent: *\nAllow: /\nSitemap: {base}sitemap.xml\n", encoding="utf-8"
)
