"""Subscription management. Content is indexed only when enabled by the operator."""

import datetime as dt
import json
import time
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from urllib.parse import urljoin
import xml.etree.ElementTree as ET
from defusedxml.ElementTree import fromstring
from .core import clean_url, now, digest, TYPES
from .providers import plain
from .network import request, MAX, Unavailable


def name(x):
    return x.tag.rsplit("}", 1)[-1].casefold()


def value(el, *tags):
    for tag in tags:
        for node in el:
            if name(node) == tag:
                if tag == "link" and node.get("rel", "alternate") != "alternate":
                    continue
                return node.get("href") or "".join(node.itertext()).strip()
    return ""


def timestamp(s):
    if s:
        for parse in (dt.datetime.fromisoformat, parsedate_to_datetime):
            try:
                return parse(s.replace("Z", "+00:00")).isoformat()
            except (ValueError, TypeError, OverflowError):
                pass
    return ""


def entries(raw, base, full=False):
    if len(raw) > MAX:
        raise ValueError("Feed too large")
    if raw.lstrip().startswith(b"{"):
        data = json.loads(raw)
        if not data.get("version", "").startswith("https://jsonfeed.org/version/"):
            raise ValueError("Invalid JSON Feed")
        source = (
            (
                item.get("title", ""),
                item.get("url") or item.get("external_url"),
                item.get("summary", ""),
                item.get("content_text") or item.get("content_html", ""),
                item.get("date_published"),
                item.get("id"),
                item.get("date_modified"),
            )
            for item in data["items"]
        )
    else:
        root = fromstring(raw, forbid_dtd=True)
        if name(root) not in ("feed", "rss", "rdf"):
            raise ValueError("Unsupported feed")
        source = (
            (
                value(el, "title"),
                value(el, "link") or value(el, "guid"),
                value(el, "summary", "description"),
                value(el, "encoded", "content"),
                value(el, "published", "pubdate", "date"),
                value(el, "guid", "id"),
                value(el, "updated"),
            )
            for el in root.iter()
            if name(el) in ("entry", "item")
        )
    seen = set()
    for i, (title, href, excerpt, content, published, guid, updated) in enumerate(source):
        if i >= 300:
            break
        if not href:
            continue
        try:
            url = clean_url(urljoin(base, href).split("#")[0])
        except ValueError:
            continue
        key = digest(base + "|" + str(guid or url))
        if key in seen or url in seen:
            continue
        seen.update((key, url))
        text = plain(excerpt or content)[:600]
        if full and content:
            text = strip_markup(content)[:60000]
        yield dict(
            id=key,
            title=plain(title or text or url)[:450],
            text=text,
            url=url,
            source="feed",
            published=timestamp(published),
            revision=timestamp(updated),
            coverage="feed text" if full and content else "feed excerpt" if text else "link",
        )


class Markup(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.text = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("style", "script", "noscript"):
            self.skip += 1
        if (
            tag == "link"
            and "alternate" in (a.get("rel") or "")
            and a.get("type")
            in (
                "application/rss+xml",
                "application/atom+xml",
                "application/feed+json",
                "application/rdf+xml",
            )
            and a.get("href")
        ):
            self.links.append(a["href"])

    def handle_endtag(self, tag):
        if tag in ("style", "script", "noscript"):
            self.skip = max(0, self.skip - 1)

    def handle_data(self, s):
        if not self.skip:
            self.text.append(s)


def strip_markup(s):
    p = Markup()
    p.feed(s)
    return " ".join(" ".join(p.text).split())


def discover(url):
    p = Markup()
    p.feed(request(url)[2].decode("utf-8", "replace"))
    return [clean_url(urljoin(url, s)) for s in p.links[:40]]


class Feeds:
    def __init__(self, engine):
        self.engine = engine
        self.db = engine.db

    def list(self):
        return {u: json.loads(c) for u, c in self.db.execute("select * from feeds")}

    def _put(self, url, config):
        with self.db:
            self.db.execute("insert or replace into feeds values(?,?)", (url, json.dumps(config)))

    def subscribe(
        self,
        url,
        *,
        label="",
        minutes=360,
        retention=30,
        full=False,
        kind="unverified claim",
        enabled=True,
    ):
        clean_url(url)
        if kind not in TYPES or not 15 <= minutes <= 43200 or not 1 <= retention <= 3650:
            raise ValueError("Invalid subscription options")
        c = self.list().get(url, {})
        c.update(
            label=label or url,
            minutes=minutes,
            retention=retention,
            full=full,
            kind=kind,
            enabled=enabled,
            due=0,
            etag="",
            modified="",
        )
        self._put(url, c)
        return c

    def remove(self, url):
        self.engine.remove(
            [x[0] for x in self.db.execute("select id from docs where subscription=?", (url,))]
        )
        with self.db:
            self.db.execute("delete from events where url=?", (url,))
            self.db.execute("delete from feeds where url=?", (url,))

    def refresh(self, url):
        c = self.list()[url]
        count = 0
        try:
            status, h, raw = request(
                url, {"If-None-Match": c["etag"], "If-Modified-Since": c["modified"]}
            )
            if status == 200:
                items = []
                for r in entries(raw, url, c["full"]):
                    until = (dt.date.today() + dt.timedelta(days=c["retention"])).isoformat()
                    prior = self.db.execute(
                        "select payload from docs where id=?", (r["id"],)
                    ).fetchone()
                    if prior:
                        until = min(json.loads(prior[0])["expires"], until)
                    items.append(dict(r, kind=c["kind"], publisher=c["label"], expires=until))
                count = self.engine.index(items, url)
                c.update(etag=h.get("etag", ""), modified=h.get("last-modified", ""))
            status = str(status)
            c["success"] = now()
        except Unavailable as e:
            status = str(e)
        except Exception as e:
            status = type(e).__name__
        c.update(status=status, checked=now(), due=time.time() + 60 * c["minutes"], changed=count)
        self._put(url, c)
        with self.db:
            self.db.execute(
                "insert into events values(?,?,?,?)", (url, c["checked"], status, count)
            )
            self.db.execute(
                "delete from events where url=? and rowid not in (select rowid from events where url=? order by rowid desc limit 80)",
                (url, url),
            )
        self.engine.purge()
        return c

    def due(self):
        self.engine.purge()
        return {
            u: self.refresh(u)
            for u, c in self.list().items()
            if c["enabled"] and c["due"] <= time.time()
        }

    def history(self, url):
        return self.db.execute(
            "select checked,status,count from events where url=? order by rowid desc limit 80",
            (url,),
        ).fetchall()

    def opml(self):
        root = ET.Element("opml", version="2.0")
        body = ET.SubElement(root, "body")
        for u, c in self.list().items():
            ET.SubElement(body, "outline", text=c["label"], type="rss", xmlUrl=u)
        return ET.tostring(root, encoding="unicode")

    def load(self, raw):
        if len(raw) > MAX:
            raise ValueError("OPML too large")
        items = [
            (clean_url(x.get("xmlUrl")), x.get("text", ""))
            for x in fromstring(raw, forbid_dtd=True).iter("outline")
            if x.get("xmlUrl")
        ]
        if len(items) > 250:
            raise ValueError("Too many subscriptions")
        for u, title in items:
            if u not in self.list():
                self.subscribe(u, label=title, enabled=False)
        return len(items)
