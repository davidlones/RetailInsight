"""Isolated, read-only search consumed by the authenticated application."""

import os, threading, datetime as dt
from typing import Literal
from pydantic import Field
from sol_search.core import Engine, TYPES
from sol_search.query import public_preview
from sol_search.providers import research, links, PROVIDERS
from sol_search.network import Ollama
from sol_search.feeds import Feeds
from . import storage as s


def discussions():
    for code, published, title, text, kind in s.dataset("discussions"):
        yield dict(
            id="discussion-" + code,
            title=title,
            text=text,
            url="https://www.reddit.com/r/walmart/comments/" + code + "/",
            kind=kind,
            source="indexed discussion",
            publisher="r/walmart",
            published=published,
            retrieved="2026-12-30",
            coverage="snippet",
            language="en",
            expires="2027-01-29",
        )


def corpus():
    # Only the public, reviewed bundle. Workspace and journal tables are never opened.
    for r in s.dataset("sources"):
        if not r["enabled"]:
            continue
        yield dict(
            id=r["source_id"],
            title=r["title"],
            text=r["summary"] + " " + " ".join(r["tags"]),
            url=r["url"],
            kind={
                "legislation": "legislation",
                "regulation": "regulation",
                "employer": "corporate communication",
                "agency": "government guidance",
            }.get(r["authority"], "reference"),
            jurisdiction=r["jurisdiction"],
            revision=r["version"],
            publisher=r["publisher"],
            retrieved=r["retrieved_at"],
            published=r["published_at"],
            coverage="summary",
            source="reviewed bundle",
            language="en",
            effective=r["effective_from"],
            until=r["effective_until"],
        )
    recalls = s.dataset("recalls")
    for r in recalls["rows"]:
        yield dict(
            id="recall-" + r["number"],
            title=r["name"],
            text="CPSC product recall " + r["number"],
            url=r["url"],
            kind="government guidance",
            jurisdiction="US",
            publisher="CPSC",
            retrieved=recalls["retrieved_at"],
            published=r["date"],
            coverage="metadata",
            source="recall snapshot",
            language="en",
        )
    yield from discussions()


def path():
    return s.HOME / "research-210.db"


def backend():
    url = os.getenv("RI_RESEARCH_EMBED", "")
    return Ollama(url) if url else None


_lock = threading.Lock()


def prepare(embed=False):
    s.HOME.mkdir(mode=0o700, parents=True, exist_ok=True)
    with _lock, Engine(path(), backend()) as e:
        docs = list(corpus())
        known = {r["id"] for r in docs}
        stale = [
            i
            for (i,) in e.db.execute("select id from docs where subscription=''")
            if i not in known
        ]
        if stale:
            e.remove(stale)
        e.index(docs)
        e.purge()
        if embed and e.embedder:
            e.embed()
        return e.status()


class Research(s.Input):
    query: str = Field(min_length=1, max_length=400)
    prior: str = Field(default="", max_length=180)
    mode: Literal["hybrid", "keyword", "semantic"] = "hybrid"
    access: Literal["local", "interactive", "external"] = "local"
    perspectives: list[Literal["law", "employer", "workers", "other"]] = Field(
        default_factory=list, max_length=4
    )
    domains: list[str] = Field(default_factory=list, max_length=6)
    jurisdiction: Literal["", "US", "TX"] = ""
    since: dt.date | None = None
    until: dt.date | None = None
    public_terms: str = Field(default="", max_length=150)
    consent: bool = False
    provider: Literal["wikipedia", "commons", "hn", "hn-links", "register", "fda", "pullpush"] = (
        "wikipedia"
    )
    public_site: str = Field(default="", max_length=100)
    import_title: str = Field(default="", max_length=160)
    import_url: str = Field(default="", max_length=900)
    import_text: str = Field(default="", max_length=6000)
    kind: str = Field(default="", max_length=40)
    feed: bool = False


def status():
    ensure_ready()
    with Engine(path(), readonly=True) as e:
        return dict(
            index=e.status(),
            providers=PROVIDERS,
            feeds=[
                dict(
                    label=c["label"],
                    status=c.get("status", "pending"),
                    updated=c.get("checked", ""),
                    history=Feeds(e).history(url)[:5],
                )
                for url, c in Feeds(e).list().items()
            ],
        )


def run(q):
    ensure_ready()
    s.check(not q.since or not q.until or q.since <= q.until, "Check your date range")
    s.check(not q.kind or q.kind in TYPES)
    extra = []
    if q.import_title or q.import_text or q.import_url:
        s.check(q.import_title and q.import_url, "Add a title and public link to the import")
        extra = [
            dict(
                title=q.import_title,
                url=q.import_url,
                text=q.import_text,
                source="temporary import",
                kind="user evidence",
                coverage="snippet" if q.import_text else "link",
            )
        ]
    opts = dict(
        domains=q.domains,
        perspectives=q.perspectives,
        prior=q.prior,
        mode=q.mode,
        jurisdiction=q.jurisdiction,
        since=q.since,
        until=q.until,
        feed=q.feed,
        kinds=[q.kind] if q.kind else [],
        limit=24,
        supplement=extra,
    )
    public = q.public_terms.strip()
    from sol_search.query import domain

    sites = [domain(q.public_site)] if q.public_site else []
    if q.access != "local":
        s.check(
            q.consent and public and public_preview(public) == public,
            "Choose only public topic words from the preview and confirm the destination.",
        )
        s.check(
            not sites
            or sites[0]
            in (
                "reddit.com",
                "reddit.com/r/walmart",
                "reddit.com/r/retail",
                "reddit.com/r/walmartemployees",
                "reddit.com/r/target",
                "reddit.com/r/lowes",
                "reddit.com/r/homedepot",
            ),
            "Choose a public community from the list.",
        )
        if q.access == "external":
            if q.provider == "pullpush":
                s.check(
                    bool(sites) and sites[0].startswith("reddit.com/r/"), "Review one community."
                )
                s.check(
                    not q.perspectives or "workers" in q.perspectives,
                    "Enable worker reports first.",
                )
            if q.provider == "hn-links":
                s.check(bool(sites), "Select a public domain for the URL index")
            opts.update(providers=[q.provider], preview=public, consent=True, public_sites=sites)
    with Engine(path(), backend(), readonly=True) as e:
        result = research(e, q.query, **opts)
    if q.access == "interactive":
        result["links"] = links(public, sites)
    return result


_initializing = threading.Lock()
_ready = set()


def ensure_ready():
    with _initializing:
        target = path()
        if target not in _ready or not target.exists():
            prepare()
            _ready.add(target)
