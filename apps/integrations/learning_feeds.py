from itertools import islice
from xml.etree import ElementTree

from django.core.exceptions import ValidationError

from apps.core.links import web_link

MAX_FEED_BYTES = 512 * 1024
MAX_FEED_ENTRIES = 48
ATOM = "{http://www.w3.org/2005/Atom}"


def feed_links(data):
    if len(data) > MAX_FEED_BYTES:
        raise ValidationError("The feed exceeds the 512 KiB limit.")
    try:
        text = data.decode("utf-8-sig")
        if "<!DOCTYPE" in text:
            raise ValidationError("Feed document type declarations are unsupported.")
        root = ElementTree.fromstring(text)
    except (UnicodeError, ElementTree.ParseError) as error:
        raise ValidationError("Enter a valid UTF-8 RSS or Atom feed.") from error
    if root.tag == "rss" and root.get("version") == "2.0":
        entries = root.iterfind("channel/item")
        title_name = "title"
    elif root.tag == f"{ATOM}feed":
        entries = root.iterfind(f"{ATOM}entry")
        title_name = f"{ATOM}title"
    else:
        raise ValidationError("Only RSS 2.0 and Atom feeds are supported.")
    links = {}
    for entry in islice(entries, MAX_FEED_ENTRIES):
        title_node = entry.find(title_name)
        title = (
            " ".join("".join(title_node.itertext()).split())
            if title_node is not None
            else ""
        )
        if root.tag == "rss":
            link = entry.findtext("link", "").strip()
        else:
            link = next(
                (
                    node.get("href", "").strip()
                    for node in entry.iterfind(f"{ATOM}link")
                    if node.get("rel", "alternate") == "alternate"
                ),
                "",
            )
        if title and len(title) <= 240 and len(link) <= 500 and web_link(link):
            links.setdefault(link, title)
    return [(title, link) for link, title in links.items()]
