"""Writes the newest blog posts and their covers into README.md."""

import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import timezone
from email.utils import parsedate_to_datetime
from html import escape
from html.parser import HTMLParser
from pathlib import Path

FEED = "https://tornike.dev/rss.xml"
SITE = "https://tornike.dev/"
COUNT = 3
README = Path(__file__).resolve().parents[2] / "README.md"
START, END = "<!-- posts:start -->", "<!-- posts:end -->"


class CoverParser(HTMLParser):
    """Finds the page's og:image."""

    cover = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "meta" and attrs.get("property") == "og:image" and not self.cover:
            self.cover = attrs.get("content")


def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": "readme-posts"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read()


def on_site(url):
    return bool(re.fullmatch(re.escape(SITE) + r"\S+", url or ""))


def parse_date(text):
    """Returns an aware datetime, or None if the date is missing or malformed."""
    try:
        date = parsedate_to_datetime(text)
    except (TypeError, ValueError):
        return None
    return date if date.tzinfo else date.replace(tzinfo=timezone.utc)


def read_posts(xml):
    posts = []
    for item in ET.fromstring(xml).iter("item"):
        title = " ".join((item.findtext("title") or "").split())
        link = (item.findtext("link") or "").strip()
        date = parse_date(item.findtext("pubDate"))
        if title and date and on_site(link):
            posts.append((date, title, link))
        else:
            print(f"Skipped invalid feed item: {title!r} {link!r}", file=sys.stderr)
    posts.sort(key=lambda post: post[0], reverse=True)
    return posts[:COUNT]


def find_cover(html):
    """Returns the cover URL, or None if the page has no cover on the site."""
    parser = CoverParser()
    parser.feed(html)
    return parser.cover if on_site(parser.cover) else None


def render(posts):
    """Renders (title, link, cover) posts as a table: covers above titles."""
    covers, titles = [], []
    for title, link, cover in posts:
        title, link = escape(title), escape(link)
        image = (
            f'<a href="{link}"><img src="{escape(cover)}" width="240" alt="{title}"></a>'
            if cover
            else ""
        )
        covers.append(f'    <td width="33%" align="center" valign="middle">{image}</td>')
        titles.append(
            f'    <td width="33%" align="center" valign="top">'
            f'<a href="{link}"><b>{title}</b></a></td>'
        )
    rows = ["  <tr>", *covers, "  </tr>", "  <tr>", *titles, "  </tr>"]
    return "\n".join(["<table>", *rows, "</table>"])


def main():
    posts = read_posts(fetch(sys.argv[1] if len(sys.argv) > 1 else FEED))
    if not posts:
        sys.exit("No posts found in the feed, README left unchanged.")

    readme = README.read_text(encoding="utf-8")
    if readme.count(START) != 1 or readme.count(END) != 1:
        sys.exit("README must contain each posts marker exactly once.")

    cards = [
        (title, link, find_cover(fetch(link).decode("utf-8", "replace")))
        for _, title, link in posts
    ]
    before, rest = readme.split(START)
    after = rest.split(END)[1]
    README.write_text(
        f"{before}{START}\n{render(cards)}\n{END}{after}", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
