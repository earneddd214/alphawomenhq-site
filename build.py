#!/usr/bin/env python3
"""Build the static site from Markdown files in content/.

Page text is sanitized so the editor cannot inject markup that changes
the shared stylesheet. Styling lives only in assets/site.css.

Links inside real pages are relative, so the same files work at
https://earneddd214.github.io/alphawomenhq-site/ and later at a domain
root. The not-found page is the exception: a short script chooses the
project prefix or the domain root, because a missing address can be any
depth. There is no CNAME file. alphawomenhq.com stays unlinked.
"""

from __future__ import annotations

import html
import re
import shutil
import sys
from html.parser import HTMLParser
from pathlib import Path

import markdown
import yaml

ROOT = Path(__file__).resolve().parent
CONTENT = ROOT / "content"
DIST = ROOT / "dist"
TEMPLATE = (ROOT / "templates" / "page.html").read_text(encoding="utf-8")
HERO = (ROOT / "templates" / "hero.html").read_text(encoding="utf-8")
SIGNUP = (ROOT / "templates" / "signup.html").read_text(encoding="utf-8")

# Project site until the owner approves a custom domain. Do not point this
# at alphawomenhq.com, and do not add a CNAME file.
PUBLIC_URL = "https://earneddd214.github.io/alphawomenhq-site/"
PROJECT_MARKER = "/alphawomenhq-site/"

PAGES = [
    {"file": "home.md", "path": "", "kind": "home"},
    {"file": "mission.md", "path": "mission/", "kind": "page"},
    {"file": "pillars.md", "path": "pillars/", "kind": "pillars"},
    {"file": "about.md", "path": "about/", "kind": "page"},
    {"file": "contact.md", "path": "contact/", "kind": "page"},
    {"file": "links.md", "path": "links/", "kind": "links", "header": False},
]

HOME_FIELDS = (
    "title",
    "nav",
    "summary",
    "tagline",
    "kicker",
    "pillars_heading",
    "pillars_lead",
    "note_heading",
    "note_lead",
    "cta_heading",
    "cta_text",
    "cta_label",
)
PAGE_FIELDS = ("title", "nav", "summary")
LINK_BUTTONS = (
    ("website_url", "Website"),
    ("facebook_url", "Facebook"),
    ("instagram_url", "Instagram"),
    ("tiktok_url", "TikTok"),
    ("x_url", "X"),
    ("youtube_url", "YouTube"),
)
TONES = ("tone-dusty", "tone-sage", "tone-lavender", "tone-gold", "tone-rose")

ALLOWED_TAGS = {
    "p",
    "h2",
    "h3",
    "h4",
    "ul",
    "ol",
    "li",
    "a",
    "strong",
    "em",
    "blockquote",
    "hr",
    "br",
    "code",
    "pre",
}
VOID_TAGS = {"br", "hr"}
SKIP_TAGS = {
    "script",
    "style",
    "iframe",
    "object",
    "embed",
    "link",
    "meta",
    "form",
    "button",
    "textarea",
    "select",
}
TOKEN = re.compile(r"\{\{([A-Z0-9_]+)\}\}")
STROKE = (
    'fill="none" stroke="currentColor" stroke-width="1.7" '
    'stroke-linecap="round" stroke-linejoin="round"'
)
ALLOWED_IMAGES = (
    "assets/logo.webp",
    "assets/logo.png",
    "assets/mark.png",
    "assets/favicon-32.png",
    "assets/apple-touch-icon.png",
)


def fail(message: str) -> None:
    print(f"build error: {message}", file=sys.stderr)
    raise SystemExit(1)


def icon(inner: str) -> str:
    return (
        '<svg viewBox="0 0 32 32" width="32" height="32" focusable="false">'
        + inner
        + "</svg>"
    )


ICONS = {
    "monday-motivation": icon(
        f'<path d="M6 22h20" {STROKE}/><path d="M10 22a6 6 0 0 1 12 0" {STROKE}/>'
        f'<path d="M16 6v4" {STROKE}/><path d="M8 10l2 2" {STROKE}/><path d="M24 10l-2 2" {STROKE}/>'
    ),
    "mom-life": icon(
        f'<circle cx="13" cy="15" r="5.5" {STROKE}/><circle cx="21" cy="18" r="3.5" {STROKE}/>'
    ),
    "boss-moves": icon(
        f'<path d="M16 26V8" {STROKE}/><path d="M9 15l7-7 7 7" {STROKE}/>'
    ),
    "grandmother-s-wisdom": icon(
        f'<circle cx="16" cy="16" r="9" {STROKE}/><circle cx="16" cy="16" r="3" {STROKE}/>'
    ),
    "unbothered": icon(
        f'<path d="M5 21h22" {STROKE}/><circle cx="16" cy="12" r="3" {STROKE}/>'
    ),
    "rest-renew": icon(
        f'<path d="M6 23h20" {STROKE}/><path d="M9 23v-4a4 4 0 0 1 8 0" {STROKE}/>'
        f'<path d="M17 19h6a3 3 0 0 1 3 3v1" {STROKE}/>'
    ),
    "sister-stories": icon(
        f'<circle cx="12" cy="16" r="5" {STROKE}/><circle cx="20" cy="16" r="5" {STROKE}/>'
    ),
    "in-her-kitchen": icon(
        f'<path d="M8 14h16" {STROKE}/><path d="M10 14c1.2 7 10.8 7 12 0" {STROKE}/>'
        f'<path d="M16 21v3" {STROKE}/>'
    ),
    "mama-me": icon(
        f'<path d="M16 26V11" {STROKE}/>'
        f'<path d="M16 18c-6-1-8-6-6-8 4 1 6 5 6 8z" {STROKE}/>'
        f'<path d="M16 14c6-1 8-6 6-8-4 1-6 5-6 8z" {STROKE}/>'
    ),
    "school-days": icon(
        f'<path d="M16 10c-3 2.5-7 3-10 2v11c3 1 7 .5 10-2 3 2.5 7 3 10 2V12c-3 1-7 .5-10-2z" {STROKE}/>'
        f'<path d="M16 10v11" {STROKE}/>'
    ),
}
DEFAULT_ICON = icon(f'<circle cx="16" cy="16" r="7" {STROKE}/>')


def depth_of(site_path: str) -> int:
    if not site_path:
        return 0
    return site_path.strip("/").count("/") + 1


def href_for(depth: int, site_path: str) -> str:
    fragment = ""
    if "#" in site_path:
        site_path, fragment = site_path.split("#", 1)
        fragment = "#" + fragment
    prefix = "../" * depth
    if site_path in ("", "/"):
        base = prefix or "./"
    else:
        base = prefix + site_path.lstrip("/")
    return base + fragment


def safe_href(href: str) -> bool:
    if any(ord(char) < 32 for char in href):
        return False
    if "\\" in href or " " in href or '"' in href or "<" in href:
        return False
    if href.startswith("/") and not href.startswith("//"):
        return True
    lowered = href.lower()
    if lowered.startswith("https://") or lowered.startswith("http://"):
        return True
    if lowered.startswith("mailto:"):
        return "@" in href
    if href == "#" or (href.startswith("#") and len(href) > 1 and " " not in href):
        return True
    return False


class Sanitizer(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.stack: list[str | None] = []
        self.skip_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._open(tag, attrs, void=False)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._open(tag, attrs, void=True)

    def _open(self, tag: str, attrs: list[tuple[str, str | None]], void: bool) -> None:
        tag = tag.lower()
        if self.skip_depth or tag in SKIP_TAGS:
            if tag in SKIP_TAGS:
                self.skip_depth += 1
            if not void:
                self.stack.append(None)
            return
        if tag == "h1":
            tag = "h2"
        if tag not in ALLOWED_TAGS:
            if not void:
                self.stack.append(None)
            return
        attr_html = ""
        if tag == "a":
            raw = ""
            for name, value in attrs:
                if name.lower() == "href" and value:
                    raw = value.strip()
            if not safe_href(raw):
                if not void:
                    self.stack.append(None)
                return
            attr_html = f' href="{html.escape(raw, quote=True)}"'
        if not void and tag not in VOID_TAGS:
            self.stack.append(tag)
            self.parts.append(f"<{tag}{attr_html}>")
        else:
            self.parts.append(f"<{tag}>")

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in SKIP_TAGS and self.skip_depth:
            self.skip_depth -= 1
        if tag in VOID_TAGS:
            return
        opened = self.stack.pop() if self.stack else None
        if opened:
            self.parts.append(f"</{opened}>")

    def handle_data(self, data: str) -> None:
        if self.skip_depth:
            return
        self.parts.append(html.escape(data))


def sanitize(fragment: str) -> str:
    cleaner = Sanitizer()
    cleaner.feed(fragment)
    cleaner.close()
    return "".join(cleaner.parts)


def rewrite_root_links(fragment: str, depth: int) -> str:
    def replace(match: re.Match[str]) -> str:
        href = match.group(1)
        if href.startswith("/") and not href.startswith("//"):
            return f'href="{href_for(depth, href.lstrip("/"))}"'
        return match.group(0)

    return re.sub(r'href="([^"]*)"', replace, fragment)


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug or "section"


def unique_slug(text: str, used: set[str]) -> str:
    base = slugify(text)
    slug = base
    number = 2
    while slug in used:
        slug = f"{base}-{number}"
        number += 1
    used.add(slug)
    return slug


def fill(template: str, mapping: dict[str, str]) -> str:
    def repl(match: re.Match[str]) -> str:
        key = match.group(1)
        if key not in mapping:
            fail(f"template placeholder {key} was not filled")
        return mapping[key]

    return TOKEN.sub(repl, template)


def need_string(data: dict, key: str, filename: str) -> str:
    value = data.get(key)
    if not isinstance(value, str) or not value.strip():
        fail(f"{filename} needs a non-empty {key}")
    return value.strip()


def parse_page(path: Path) -> tuple[dict, str]:
    text = path.read_text(encoding="utf-8").replace("\r\n", "\n").replace("\r", "\n")
    if not text.startswith("---\n"):
        fail(f"{path.name} is missing front matter")
    end = text.find("\n---\n", 4)
    if end == -1:
        fail(f"{path.name} front matter does not close")
    try:
        data = yaml.safe_load(text[4:end]) or {}
    except yaml.YAMLError as exc:
        fail(f"{path.name} front matter is not valid YAML: {exc}")
    if not isinstance(data, dict):
        fail(f"{path.name} front matter must be a mapping")
    return data, text[end + 5 :].strip()


def clean_email(value: object, filename: str) -> str:
    if not isinstance(value, str):
        fail(f"{filename} needs an email address")
    email = value.strip()
    if email.lower().startswith("mailto:"):
        email = email[7:]
    if any(char in email for char in '<>"\'\\ \n\r\t') or email.count("@") != 1:
        fail(f"{filename} email must look like hello@alphawomenhq.com")
    local, domain = email.split("@")
    if not local or "." not in domain or domain.startswith(".") or domain.endswith("."):
        fail(f"{filename} email must look like hello@alphawomenhq.com")
    return email


def clean_public_url(value: object, label: str, filename: str) -> str:
    if not isinstance(value, str) or not value.strip():
        fail(f"{filename} {label} is empty. Use # until the account exists.")
    url = value.strip()
    if url == "#":
        return "#"
    if not safe_href(url):
        fail(f"{filename} {label} must be #, a site path such as /, or an https address.")
    return url


def render_markdown(body: str, depth: int) -> str:
    if not body.strip():
        fail("a page body is empty")
    rendered = markdown.markdown(
        body,
        extensions=["extra", "sane_lists"],
        output_format="html",
    )
    cleaned = rewrite_root_links(sanitize(rendered), depth)
    if "<img" in cleaned.lower() or "<script" in cleaned.lower() or "<style" in cleaned.lower():
        fail("page text still contains an image, script, or style")
    return cleaned


def decorate(fragment: str) -> str:
    fragment = re.sub(
        r"<p>(<strong>Placeholder:</strong>)",
        r'<p class="placeholder">\1',
        fragment,
        count=1,
    )
    used: set[str] = set()

    def repl(match: re.Match[str]) -> str:
        inner = match.group(1)
        text = re.sub(r"<[^>]+>", "", inner)
        slug = unique_slug(text, used)
        return f'<h2 id="{slug}">{inner}</h2>'

    return re.sub(r"<h2>(.*?)</h2>", repl, fragment, flags=re.S)


def load_pages() -> list[dict]:
    loaded = []
    for spec in PAGES:
        data, body = parse_page(CONTENT / spec["file"])
        page = {**spec, "body": body}
        if spec["kind"] == "home":
            for key in HOME_FIELDS:
                page[key] = need_string(data, key, spec["file"])
        else:
            for key in PAGE_FIELDS:
                page[key] = need_string(data, key, spec["file"])
        if spec["kind"] == "pillars":
            items = data.get("pillars")
            if not isinstance(items, list) or not items:
                fail(f"{spec['file']} needs at least one pillar")
            pillars = []
            used: set[str] = set()
            for index, item in enumerate(items, start=1):
                if not isinstance(item, dict):
                    fail(f"{spec['file']} pillar {index} needs a name and a description")
                name = item.get("name")
                description = item.get("description")
                if not isinstance(name, str) or not name.strip():
                    fail(f"{spec['file']} pillar {index} needs a name")
                if not isinstance(description, str) or not description.strip():
                    fail(f"{spec['file']} pillar {index} needs a description")
                pillars.append(
                    {
                        "name": name.strip(),
                        "description": description.strip(),
                        "slug": unique_slug(name, used),
                    }
                )
            page["pillars"] = pillars
        if spec["kind"] == "links":
            for key, label in LINK_BUTTONS:
                page[key] = clean_public_url(data.get(key), label, spec["file"])
            page["email"] = clean_email(data.get("email"), spec["file"])
        if not body.strip():
            fail(f"{spec['file']} needs body text")
        loaded.append(page)
    return loaded


def anchor(mode: str, depth: int, path: str, text: str, current: str | None = None, classes: str = "") -> str:
    attrs = []
    if classes:
        attrs.append(f'class="{classes}"')
    if mode == "root":
        attrs.append('href="#"')
        attrs.append(f'data-href="{html.escape(path, quote=True)}"')
    else:
        attrs.append(f'href="{html.escape(href_for(depth, path), quote=True)}"')
    if current is not None and path == current:
        attrs.append('aria-current="page"')
    return f'<a {" ".join(attrs)}>{html.escape(text)}</a>'


def logo_html(mode: str, depth: int, site_name: str) -> str:
    if mode == "root":
        attr = 'href="#" data-href=""'
        image = '<img class="logo-mark" alt="" width="192" height="192" data-src="assets/mark.png">'
    else:
        attr = f'href="{html.escape(href_for(depth, ""), quote=True)}"'
        src = html.escape(href_for(depth, "assets/mark.png"), quote=True)
        image = f'<img class="logo-mark" src="{src}" alt="" width="192" height="192">'
    return (
        f'<a class="logo" {attr}>{image}'
        f'<span class="logo-word">{html.escape(site_name)}</span></a>'
    )


def nav_html(pages: list[dict], mode: str, depth: int, current: str | None, footer: bool) -> str:
    items = []
    for page in pages:
        if not footer and not page.get("header", True):
            continue
        link = anchor(mode, depth, page["path"], page["nav"], current=current)
        items.append(f"          <li>{link}</li>")
    return "\n".join(items)


def pillar_grid(records: list[dict], depth: int, linked: bool) -> str:
    items = []
    for index, pillar in enumerate(records):
        tone = TONES[index % len(TONES)]
        graphic = ICONS.get(pillar["slug"], DEFAULT_ICON)
        name = html.escape(pillar["name"])
        description = html.escape(pillar["description"])
        if linked:
            href = html.escape(href_for(depth, f"pillars/#{pillar['slug']}"), quote=True)
            title = f'<h3><a class="card-link" href="{href}">{name}</a></h3>'
            item_id = ""
        else:
            title = f"<h2>{name}</h2>"
            item_id = f' id="{html.escape(pillar["slug"], quote=True)}"'
        items.append(
            f'          <li class="pillar-card {tone}"{item_id}>\n'
            f'            <div class="pillar-icon" aria-hidden="true">{graphic}</div>\n'
            f"            {title}\n"
            f"            <p>{description}</p>\n"
            "          </li>"
        )
    return '        <ul class="pillar-grid">\n' + "\n".join(items) + "\n        </ul>"


def banner(title: str, summary: str, depth: int, mode: str) -> str:
    home = anchor(mode, depth, "", "Home")
    return (
        '    <header class="page-banner">\n'
        '      <div class="wrap">\n'
        '        <nav class="crumbs" aria-label="Breadcrumb">\n'
        f"          {home}\n"
        '          <span aria-hidden="true">/</span>\n'
        f'          <span aria-current="page">{html.escape(title)}</span>\n'
        "        </nav>\n"
        f"        <h1>{html.escape(title)}</h1>\n"
        f'        <p class="summary">{html.escape(summary)}</p>\n'
        "      </div>\n"
        "    </header>"
    )


def home_main(page: dict, depth: int) -> str:
    hero = fill(
        HERO,
        {
            "KICKER": html.escape(page["kicker"]),
            "TITLE": html.escape(page["title"]),
            "TAGLINE": html.escape(page["tagline"]),
            "SUMMARY": html.escape(page["summary"]),
        },
    )
    note = decorate(render_markdown(page["body"], depth))
    contact = html.escape(href_for(depth, "contact/"), quote=True)
    grid = pillar_grid(page["pillars_shared"], depth, linked=True)
    return (
        f"{hero}\n"
        '    <section class="pillar-band" aria-labelledby="pillars-heading">\n'
        '      <div class="wrap">\n'
        f'        <h2 id="pillars-heading">{html.escape(page["pillars_heading"])}</h2>\n'
        f'        <p class="lead">{html.escape(page["pillars_lead"])}</p>\n'
        f"{grid}\n"
        "      </div>\n"
        "    </section>\n"
        '    <section class="note-band" aria-labelledby="note-heading">\n'
        '      <div class="wrap note-wrap">\n'
        f'        <h2 id="note-heading">{html.escape(page["note_heading"])}</h2>\n'
        f'        <p class="lead">{html.escape(page["note_lead"])}</p>\n'
        '        <article class="encouragement">\n'
        f"{note}\n"
        "        </article>\n"
        "      </div>\n"
        "    </section>\n"
        '    <section class="cta-band" aria-labelledby="cta-heading">\n'
        '      <div class="wrap cta-inner">\n'
        "        <div>\n"
        f'          <h2 id="cta-heading">{html.escape(page["cta_heading"])}</h2>\n'
        f'          <p>{html.escape(page["cta_text"])}</p>\n'
        "        </div>\n"
        f'        <p class="cta-action"><a class="button" href="{contact}">{html.escape(page["cta_label"])}</a></p>\n'
        "      </div>\n"
        "    </section>\n"
        f"{SIGNUP}"
    )


def pillars_main(page: dict, depth: int) -> str:
    intro = decorate(render_markdown(page["body"], depth))
    grid = pillar_grid(page["pillars"], depth, linked=False)
    return (
        f"{banner(page['title'], page['summary'], depth, 'relative')}\n"
        '    <div class="wrap page-body">\n'
        '      <div class="prose">\n'
        f"{intro}\n"
        "      </div>\n"
        f"{grid}\n"
        "    </div>"
    )


def article_main(page: dict, depth: int) -> str:
    body = decorate(render_markdown(page["body"], depth))
    return (
        f"{banner(page['title'], page['summary'], depth, 'relative')}\n"
        '    <div class="wrap page-body">\n'
        '      <div class="prose">\n'
        f"{body}\n"
        "      </div>\n"
        "    </div>"
    )


def link_href(url: str, depth: int) -> str:
    if url == "#":
        return "#"
    if url.startswith("/") and not url.startswith("//"):
        return href_for(depth, url.lstrip("/"))
    return url


def button_html(label: str, href: str, placeholder: bool) -> str:
    kind = "is-placeholder" if placeholder else "is-live"
    todo = ""
    if placeholder:
        todo = (
            '<span class="todo">TODO</span>'
            '<span class="visually-hidden"> placeholder, account not created yet</span>'
        )
    return (
        f'          <li><a class="link-button {kind}" href="{html.escape(href, quote=True)}">'
        f'<span class="link-button-label">{html.escape(label)}</span>{todo}</a></li>\n'
    )


def links_main(page: dict, site_name: str, tagline: str, depth: int) -> str:
    buttons = []
    for key, label in LINK_BUTTONS:
        url = page[key]
        buttons.append(button_html(label, link_href(url, depth), url == "#"))
    buttons.append(button_html("Email", f"mailto:{page['email']}", False))
    intro = decorate(render_markdown(page["body"], depth))
    logo = href_for(depth, "assets/logo.webp")
    fallback = href_for(depth, "assets/logo.png")
    return (
        '    <div class="wrap links-panel">\n'
        f'      <h1 class="visually-hidden">{html.escape(site_name)}</h1>\n'
        f'      <p class="visually-hidden">{html.escape(tagline)}</p>\n'
        '      <picture class="links-logo">\n'
        f'        <source srcset="{html.escape(logo, quote=True)}" type="image/webp">\n'
        '        <img src="'
        f'{html.escape(fallback, quote=True)}" width="960" height="802" '
        'alt="ALPHA WOMEN. A letter A with a woman\'s profile, and the words Created for more.">\n'
        "      </picture>\n"
        '      <div class="links-intro">\n'
        f"{intro}\n"
        "      </div>\n"
        '      <nav aria-label="Social and contact links">\n'
        '        <ul class="link-stack">\n'
        f'{"".join(buttons)}'
        "        </ul>\n"
        "      </nav>\n"
        "    </div>"
    )


def missing_main() -> str:
    home = anchor("root", 0, "", "Back to the home page")
    return (
        f"{banner('Page not found', 'That address is not a page on this site.', 0, 'root')}\n"
        '    <div class="wrap page-body">\n'
        '      <div class="prose">\n'
        "        <p>The link may be old, or the address may have an extra word in it.</p>\n"
        f"        <p>{home}</p>\n"
        "      </div>\n"
        "    </div>"
    )


def head_assets(depth: int) -> str:
    png = href_for(depth, "assets/favicon-32.png")
    apple = href_for(depth, "assets/apple-touch-icon.png")
    css = href_for(depth, "assets/site.css")
    return (
        f'  <link rel="icon" href="{png}" type="image/png" sizes="32x32">\n'
        f'  <link rel="apple-touch-icon" href="{apple}" sizes="180x180">\n'
        f'  <link rel="stylesheet" href="{css}">'
    )


def head_assets_404() -> str:
    script = """  <script>
    (function () {
      var path = location.pathname;
      var marker = "__MARKER__";
      var at = path.indexOf(marker);
      var root = at === -1 ? "/" : path.slice(0, at + marker.length);
      window.__siteRoot = root;
      var files = [
        ["icon", "assets/favicon-32.png", "image/png", "32x32"],
        ["apple-touch-icon", "assets/apple-touch-icon.png", "", "180x180"],
        ["stylesheet", "assets/site.css", "text/css", ""]
      ];
      for (var i = 0; i < files.length; i++) {
        var link = document.createElement("link");
        link.rel = files[i][0];
        if (files[i][2]) {
          link.type = files[i][2];
        }
        if (files[i][3]) {
          link.sizes = files[i][3];
        }
        link.href = root + files[i][1];
        document.head.appendChild(link);
      }
    })();
  </script>"""
    return script.replace("__MARKER__", PROJECT_MARKER)


def foot_script_404() -> str:
    return """  <script>
    (function () {
      var root = window.__siteRoot || "/";
      var nodes = document.querySelectorAll("[data-href]");
      for (var i = 0; i < nodes.length; i++) {
        var suffix = nodes[i].getAttribute("data-href") || "";
        nodes[i].setAttribute("href", root + suffix);
      }
      var images = document.querySelectorAll("[data-src]");
      for (var j = 0; j < images.length; j++) {
        images[j].setAttribute("src", root + images[j].getAttribute("data-src"));
      }
    })();
  </script>"""


def body_class(site_path: str) -> str:
    if not site_path:
        return "page-home"
    return "page-" + site_path.strip("/").split("/")[0]


def document_title(page: dict, site_name: str, tagline: str) -> str:
    if page["path"] == "":
        return f"{page['title']} — {tagline}"
    if page["kind"] == "links":
        return f"Links — {site_name}"
    return f"{page['title']} — {site_name}"


def render_page(
    *,
    summary: str,
    document: str,
    canonical: str,
    assets: str,
    css_class: str,
    logo: str,
    nav: str,
    footer_nav: str,
    tagline: str,
    email: str,
    site_name: str,
    foot: str,
    main: str,
) -> str:
    return fill(
        TEMPLATE,
        {
            "SUMMARY": html.escape(summary, quote=True),
            "DOCUMENT_TITLE": html.escape(document, quote=True),
            "CANONICAL": html.escape(canonical, quote=True),
            "HEAD_ASSETS": assets,
            "BODY_CLASS": css_class,
            "LOGO": logo,
            "NAV": nav,
            "FOOTER_NAV": footer_nav,
            "TAGLINE": html.escape(tagline, quote=True),
            "EMAIL": html.escape(email, quote=True),
            "SITE_NAME": html.escape(site_name, quote=True),
            "FOOT_SCRIPT": foot,
            "MAIN": main,
        },
    )


def output_file(site_path: str) -> Path:
    if site_path == "":
        return DIST / "index.html"
    return DIST / site_path / "index.html"


def channel(value: float) -> float:
    value = value / 255
    if value <= 0.04045:
        return value / 12.92
    return ((value + 0.055) / 1.055) ** 2.4


def contrast(foreground: str, background: str) -> float:
    def lum(color: str) -> float:
        red = int(color[1:3], 16)
        green = int(color[3:5], 16)
        blue = int(color[5:7], 16)
        return 0.2126 * channel(red) + 0.7152 * channel(green) + 0.0722 * channel(blue)

    lighter = max(lum(foreground), lum(background))
    darker = min(lum(foreground), lum(background))
    return (lighter + 0.05) / (darker + 0.05)


def check_colors() -> None:
    pairs = [
        ("#3B2A30", "#FFF8F3"),
        ("#3B2A30", "#F6D5DA"),
        ("#3B2A30", "#B9CDBB"),
        ("#3B2A30", "#D9CCE6"),
        ("#3B2A30", "#FFFFFF"),
        ("#A8576C", "#FFF8F3"),
        ("#8A6A2F", "#FFF8F3"),
        ("#7B655B", "#FFF8F3"),
        ("#FFF8F3", "#3B2A30"),
        ("#FFF8F3", "#A8576C"),
        ("#C9A66B", "#3B2A30"),
        ("#F6D5DA", "#3B2A30"),
    ]
    for foreground, background in pairs:
        ratio = contrast(foreground, background)
        if ratio < 4.5:
            fail(f"contrast {foreground} on {background} is {ratio:.2f}, below 4.5")


def self_check() -> None:
    if (ROOT / "CNAME").exists():
        fail("CNAME must not exist. The custom domain stays unlinked until the owner approves it.")
    if not PUBLIC_URL.startswith("https://earneddd214.github.io/alphawomenhq-site/"):
        fail("PUBLIC_URL must be the GitHub Pages project address")
    if "alphawomenhq.com" in PUBLIC_URL:
        fail("PUBLIC_URL must not use the custom domain yet")
    if href_for(0, "") != "./" or href_for(1, "") != "../":
        fail("home links are not relative")
    if href_for(0, "assets/site.css") != "assets/site.css":
        fail("home asset link is not relative")
    if href_for(1, "pillars/#monday") != "../pillars/#monday":
        fail("fragment links were not rewritten for nested pages")
    sample = (
        '<p style="color:red" onclick="alert(1)">Hi</p>'
        "<script>alert(1)</script><style>body{color:red}</style>"
        '<a href="javascript:alert(1)">bad</a>'
        '<a href="mailto:hello@alphawomenhq.com">mail</a>'
        '<a href="/contact/">Contact</a>'
        '<form action="https://evil.example"><button>Send</button></form>'
        "<img alt='photo' src='person.jpg'>"
        "<h1>Title</h1>"
    )
    clean = sanitize(sample)
    lowered = clean.lower()
    if any(token in lowered for token in ("script", "style", "onclick", "javascript:", "evil.example", "<img", "send")):
        fail(f"sanitizer kept unsafe markup: {clean}")
    if 'href="mailto:hello@alphawomenhq.com"' not in clean or 'href="/contact/"' not in clean:
        fail(f"sanitizer dropped a safe link: {clean}")
    if "<h2>Title</h2>" not in clean or "<p>Hi</p>" not in clean:
        fail(f"sanitizer dropped safe text: {clean}")
    rewritten = rewrite_root_links('<a href="/contact/">Contact</a>', 1)
    if rewritten != '<a href="../contact/">Contact</a>':
        fail(f"root links were not rewritten: {rewritten}")
    check_colors()


def check_links(page_file: Path, text: str) -> None:
    label = str(page_file.relative_to(DIST))
    for href in re.findall(r'\shref="([^"]*)"', text):
        path, _, fragment = href.partition("#")
        if path.startswith(("http://", "https://", "mailto:")):
            continue
        if path.startswith("/") or path.startswith("//"):
            fail(f"{label} uses a root path that breaks the project site: {href}")
        if path == "":
            target = page_file
        else:
            target = (page_file.parent / path).resolve()
            try:
                target.relative_to(DIST.resolve())
            except ValueError:
                fail(f"{label} escapes the site: {href}")
            if target.is_dir():
                target = target / "index.html"
        if not target.is_file():
            fail(f"{label} links to missing {href}")
        if fragment and f'id="{fragment}"' not in target.read_text(encoding="utf-8"):
            fail(f"{label} links to missing #{fragment}")


def check_data_hrefs(text: str, label: str) -> None:
    for href in re.findall(r'data-href="([^"]*)"', text):
        path, _, fragment = href.partition("#")
        if path == "":
            target = DIST / "index.html"
        else:
            target = DIST / path / "index.html"
        if not target.is_file():
            fail(f"{label} data-href is missing {href}")
        if fragment and f'id="{fragment}"' not in target.read_text(encoding="utf-8"):
            fail(f"{label} data-href is missing #{fragment}")


def check_forms(text: str, label: str) -> None:
    forms = re.findall(r"<form\b.*?</form>", text, flags=re.S | re.I)
    if label == "index.html":
        if len(forms) != 1:
            fail(f"expected one signup form, found {len(forms)}")
        form = forms[0]
        if "disabled" not in form or "Coming soon" not in form:
            fail("signup placeholder can be submitted")
        if "http://" in form or "https://" in form:
            fail("signup form points off the site")
    elif forms:
        fail(f"{label} has a form")


def check_images(page_file: Path, text: str, label: str) -> None:
    for tag in re.findall(r"<img\b[^>]*>", text, flags=re.I):
        if not re.search(r'\salt="[^"]*"', tag):
            fail(f"{label} has an image without alt text")
        src_match = re.search(r'\s(?:src|data-src)="([^"]*)"', tag)
        if not src_match:
            fail(f"{label} has an image without a source")
        src = src_match.group(1)
        if not any(src.endswith(name) for name in ALLOWED_IMAGES):
            fail(f"{label} uses an unexpected image: {src}")
        if src_match.group(0).strip().startswith("src="):
            target = (page_file.parent / src).resolve()
            try:
                target.relative_to(DIST.resolve())
            except ValueError:
                fail(f"{label} image escapes the site: {src}")
            if not target.is_file():
                fail(f"{label} image is missing: {src}")
        elif not (DIST / src).is_file():
            fail(f"{label} image is missing: {src}")
    for src in re.findall(r'\ssrcset="([^"]+)"', text):
        if not any(src.endswith(name) for name in ALLOWED_IMAGES):
            fail(f"{label} uses an unexpected image: {src}")
        target = (page_file.parent / src).resolve()
        if not target.is_file():
            fail(f"{label} image is missing: {src}")


def verify(pages: list[dict], email: str) -> None:
    if (DIST / "CNAME").exists() or (ROOT / "CNAME").exists():
        fail("the published site must not contain a CNAME file")
    if (DIST / "cms-auth").exists():
        fail("dist contains the OAuth proxy, which must not be published")
    signup_ids = 0
    html_files = [path for path in DIST.rglob("*.html")]
    for page_file in html_files:
        text = page_file.read_text(encoding="utf-8")
        label = str(page_file.relative_to(DIST))
        if 'name="robots" content="noindex"' not in text:
            fail(f"{label} is missing the noindex tag")
        if re.search(r"<style|\sstyle=", text, re.I):
            fail(f"{label} contains inline styling")
        if re.search(r'(?:href|src)="/', text):
            fail(f"{label} has a root-relative path")
        if "tel:" in text.lower():
            fail(f"{label} has a phone link")
        check_images(page_file, text, label)
        check_links(page_file, text)
        check_data_hrefs(text, label)
        ids = re.findall(r'\sid="([^"]+)"', text)
        if len(ids) != len(set(ids)):
            fail(f"{label} has a repeated id")
        signup_ids += text.count('id="signup-email"')
        if "admin" in page_file.parts:
            continue
        if len(re.findall(r"<h1\b", text)) != 1:
            fail(f"{label} should have one h1")
        canonicals = re.findall(r'rel="canonical" href="([^"]+)"', text)
        if len(canonicals) != 1:
            fail(f"{label} needs one canonical URL")
        if "alphawomenhq.com" in canonicals[0] or not canonicals[0].startswith(PUBLIC_URL):
            fail(f"{label} canonical is not the GitHub Pages address")
        check_forms(text, page_file.name if page_file.parent == DIST else label)
        if page_file.name == "404.html":
            if PROJECT_MARKER not in text or "assets/site.css" not in text:
                fail("the not-found page cannot choose the project path or the domain root")
            continue
        styles = [
            href
            for href in re.findall(r'rel="stylesheet" href="([^"]+)"', text)
            if "fonts.googleapis.com" not in href
        ]
        if styles != [href_for(depth_of(rel_path(page_file)), "assets/site.css")]:
            fail(f"{label} is not using the single site stylesheet")
    if signup_ids != 1:
        fail(f"expected the signup placeholder once, found {signup_ids}")

    home = (DIST / "index.html").read_text(encoding="utf-8")
    header = home.split('<nav class="site-nav"', 1)[1].split("</nav>", 1)[0]
    footer = home.split("<footer", 1)[1]
    if ">Links<" in header or ">Links<" not in footer:
        fail("the link-in-bio page should be in the footer, not the header")
    if 'href="assets/site.css"' not in home or 'href="contact/"' not in home:
        fail("home links are not relative")
    for heading in ("The problem", "Tips", "Solution", "You are known, and you are loved"):
        if heading not in home:
            fail(f"home is missing the sample note: {heading}")
    pillars = next(page for page in pages if page["kind"] == "pillars")
    for pillar in pillars["pillars"]:
        if html.escape(pillar["name"]) not in home:
            fail(f"home is missing the pillar {pillar['name']}")
    mission = (DIST / "mission" / "index.html").read_text(encoding="utf-8")
    if 'href="../assets/site.css"' not in mission:
        fail("nested pages are not using relative assets")
    about = (DIST / "about" / "index.html").read_text(encoding="utf-8")
    if 'class="placeholder"' not in about or "Placeholder:" not in about:
        fail("the about page is missing its founder-story placeholder")
    contact = (DIST / "contact" / "index.html").read_text(encoding="utf-8")
    if "mailto:" not in contact or "<form" in contact.lower():
        fail("the contact page should be an email link, not a form")
    links = (DIST / "links" / "index.html").read_text(encoding="utf-8")
    todo_count = links.count('class="todo"')
    expected_todos = sum(1 for key, _label in LINK_BUTTONS if next(p for p in pages if p["kind"] == "links")[key] == "#")
    if todo_count != expected_todos:
        fail(f"expected {expected_todos} TODO social buttons, found {todo_count}")
    if f"mailto:{email}" not in links or f"mailto:{email}" not in home:
        fail("the footer and link-in-bio email do not match")
    admin = (DIST / "admin" / "index.html").read_text(encoding="utf-8")
    if "decap-cms@3.19.0" not in admin:
        fail("the editor page is not loading Decap")
    config = (DIST / "admin" / "config.yml").read_text(encoding="utf-8")
    if "assets/site.css" in config or "templates/" in config:
        fail("the editor config lists styling files")
    if "repo: earneddd214/alphawomenhq-site" not in config:
        fail("the editor is pointed at the wrong repository")
    if "site_url: https://earneddd214.github.io/alphawomenhq-site" not in config:
        fail("the editor site address is not the GitHub Pages project URL")
    for line in config.splitlines():
        stripped = line.strip()
        if stripped.startswith("base_url:") and ("alphawomenhq.com" in stripped or "github.io" in stripped):
            fail("base_url must be the OAuth proxy, not the website address")
        if stripped.startswith("site_url:") and "alphawomenhq.com" in stripped:
            fail("site_url must stay on GitHub Pages until the owner approves the domain")


def rel_path(page_file: Path) -> str:
    relative = page_file.relative_to(DIST)
    if relative.name != "index.html":
        return ""
    parent = relative.parent.as_posix()
    if parent == ".":
        return ""
    return parent + "/"


def build() -> None:
    self_check()
    pages = load_pages()
    home = next(page for page in pages if page["kind"] == "home")
    pillar_page = next(page for page in pages if page["kind"] == "pillars")
    links_page = next(page for page in pages if page["kind"] == "links")
    home["pillars_shared"] = pillar_page["pillars"]
    site_name = home["title"]
    tagline = home["tagline"]
    email = links_page["email"]

    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir()

    for page in pages:
        depth = depth_of(page["path"])
        if page["kind"] == "home":
            main = home_main(page, depth)
        elif page["kind"] == "pillars":
            main = pillars_main(page, depth)
        elif page["kind"] == "links":
            main = links_main(page, site_name, tagline, depth)
        else:
            main = article_main(page, depth)
        html_text = render_page(
            summary=page["summary"],
            document=document_title(page, site_name, tagline),
            canonical=PUBLIC_URL + page["path"],
            assets=head_assets(depth),
            css_class=body_class(page["path"]),
            logo=logo_html("relative", depth, site_name),
            nav=nav_html(pages, "relative", depth, page["path"], footer=False),
            footer_nav=nav_html(pages, "relative", depth, page["path"], footer=True),
            tagline=tagline,
            email=email,
            site_name=site_name,
            foot="",
            main=main,
        )
        dest = output_file(page["path"])
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(html_text, encoding="utf-8")

    missing = render_page(
        summary="That address is not a page on this site.",
        document=f"Page not found — {site_name}",
        canonical=PUBLIC_URL,
        assets=head_assets_404(),
        css_class="page-404",
        logo=logo_html("root", 0, site_name),
        nav=nav_html(pages, "root", 0, None, footer=False),
        footer_nav=nav_html(pages, "root", 0, None, footer=True),
        tagline=tagline,
        email=email,
        site_name=site_name,
        foot=foot_script_404(),
        main=missing_main(),
    )
    (DIST / "404.html").write_text(missing, encoding="utf-8")

    shutil.copytree(ROOT / "assets", DIST / "assets")
    shutil.copytree(ROOT / "admin", DIST / "admin")
    (DIST / ".nojekyll").write_text("", encoding="utf-8")
    verify(pages, email)


if __name__ == "__main__":
    build()
