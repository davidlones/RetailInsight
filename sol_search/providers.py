"""Explicit public providers. Transport failures are isolated and results remain ephemeral."""

import concurrent.futures
import html
import json
import re
import time
import threading
from urllib.parse import urlencode, quote, urlsplit
from .network import request, loopback, Unavailable
from .core import Engine, normalize, digest, compare
from .pullpush import reviewed_subreddit, submissions
from .query import domain, public_preview, parse_query, matches

PROVIDERS = {
    "wikipedia": "Wikipedia pages",
    "commons": "Wikimedia Commons media",
    "pullpush": "PullPush public Reddit submissions",
    "hn": "Hacker News stories",
    "hn-links": "Hacker News outbound URLs",
    "register": "US Federal Register",
    "fda": "US FDA food enforcement",
    "searxng": "Operator-configured SearXNG",
}
LINKS = {
    "Google": "https://www.google.com/search?",
    "Bing": "https://www.bing.com/search?",
    "DuckDuckGo": "https://duckduckgo.com/?",
    "Brave": "https://search.brave.com/search?",
    "Mojeek": "https://www.mojeek.com/search?",
}


def links(q, sites=()):
    terms = q + " " + (" OR ".join("site:" + domain(d) for d in sites))
    return {k: v + urlencode({"q": terms.strip()}) for k, v in LINKS.items()}


def plain(s):
    return " ".join(html.unescape(re.sub("<[^>]*>", " ", s or "")).split())[:1100]


def fetch(name, q, sites=(), lang="en", searxng=""):
    def get(url, **p):
        status, _, body = request(url + "?" + urlencode(p))
        if status != 200:
            raise Unavailable("HTTP " + str(status))
        return json.loads(body)

    if name in ("wikipedia", "commons"):
        if not re.fullmatch("[a-z]{2,3}", lang):
            raise ValueError("Language code required")
        base = "https://" + (
            lang + ".wikipedia.org" if name == "wikipedia" else "commons.wikimedia.org"
        )
        for row in get(
            base + "/w/rest.php/v1/search/page",
            q=("file: " if name == "commons" else "") + q,
            limit=8,
        )["pages"]:
            yield dict(
                title=row["title"],
                url=base + "/wiki/" + quote(row["key"], safe=":/_"),
                text=plain(row.get("excerpt")),
                kind="media" if name == "commons" else "reference",
                language=lang,
            )
    elif name == "pullpush":
        sub = reviewed_subreddit(q, sites)
        payload = get(
            "https://api.pullpush.io/reddit/search/submission/",
            subreddit=sub,
            q=q,
            size=12,
            sort="desc",
            sort_type="created_utc",
        )
        yield from submissions(payload, sub, q)
    elif name in ("hn", "hn-links"):
        p = dict(tags="story", hitsPerPage=20, query=q)
        if name == "hn-links":
            if not sites:
                raise ValueError("Choose a domain for URL search")
            p.update(query=sites[0], restrictSearchableAttributes="url")
        for row in get("https://hn.algolia.com/api/v1/search", **p)["hits"]:
            u = row.get("url") or "https://news.ycombinator.com/item?id=" + row["objectID"]
            if u.startswith("https://") and row.get("title"):
                yield dict(
                    title=row["title"],
                    url=u,
                    kind="community link",
                    coverage="link",
                    thread="https://news.ycombinator.com/item?id=" + row["objectID"],
                    published=row["created_at"],
                    publisher="Hacker News submission",
                )
    elif name == "register":
        for row in get(
            "https://www.federalregister.gov/api/v1/documents.json",
            **{"conditions[term]": q, "per_page": 8},
        )["results"]:
            yield dict(
                title=row["title"][:500],
                text=plain(row.get("abstract")),
                kind="government guidance" if row.get("type") != "Rule" else "regulation",
                jurisdiction="US",
                url=row["html_url"],
                published=row["publication_date"],
                revision=row["document_number"],
            )
    elif name == "fda":
        for row in get("https://api.fda.gov/food/enforcement.json", search=q, limit=8)["results"]:
            d = row.get("report_date", "")
            yield dict(
                title=row["product_description"][:350],
                text=row["reason_for_recall"][:900],
                url="https://api.fda.gov/food/enforcement.json?"
                + urlencode({"search": 'recall_number:"' + row["recall_number"] + '"'}),
                kind="government guidance",
                jurisdiction="US",
                revision=row["recall_number"],
                published=d[:4] + "-" + d[4:6] + "-" + d[6:8] if d else "",
            )
    elif name == "searxng":
        if not searxng:
            raise Unavailable("Not configured")
        params = urlencode(
            {"q": q + " " + " OR ".join("site:" + s for s in sites), "format": "json"}
        )
        for row in loopback(searxng, "/search?" + params)["results"][:12]:
            yield dict(
                title=plain(row["title"])[:500],
                url=row["url"],
                text=plain(row.get("content")),
                kind="unverified claim",
            )
    else:
        raise ValueError("Unknown provider")


_cache = {}
_lock = threading.Lock()
_pool = concurrent.futures.ThreadPoolExecutor(max_workers=3)


# Only provider documents reach this cache. Queries and temporary user imports never do.
_vectors = {}


def _embed_public(tmp):
    model = tmp.embedder.version
    now = time.monotonic()
    hashes = [r[0] for r in tmp.db.execute("select distinct hash from chunks")]
    with _lock:
        for key in list(_vectors):
            if _vectors[key][0] <= now:
                del _vectors[key]
        reusable = [(h, model, _vectors[model, h][1]) for h in hashes if (model, h) in _vectors]
    with tmp.db:
        tmp.db.executemany("insert or ignore into vectors values(?,?,?)", reusable)
    tmp.embed(batch=12)
    rows = tmp.db.execute("select hash,body from vectors where model=?", (model,)).fetchall()
    with _lock:
        for h, body in rows:
            # Repeated reads cannot extend retention.
            _vectors.setdefault((model, h), (now + 300, body))
        while len(_vectors) > 256:
            del _vectors[next(iter(_vectors))]


def federate(query, providers, *, sites=(), lang="en", searxng="", consent=False, ttl=300):
    if (
        consent is not True
        or not isinstance(query, str)
        or not query.strip()
        or len(query) > 160
        or len(sites) > 8
        or len(providers) > len(PROVIDERS)
        or not set(providers) <= set(PROVIDERS)
    ):
        raise ValueError("Review your public query and providers first")
    sites = [domain(d) for d in sites]
    if "pullpush" in providers:
        # Fail before dispatching even a sibling provider with an unsafe preview.
        reviewed_subreddit(query, sites)

    def attempt(name):
        start = time.perf_counter()
        key = digest(json.dumps([name, query, sites, lang, searxng]))
        with _lock:
            for k in list(_cache):
                if _cache[k][0] <= time.monotonic():
                    del _cache[k]
            if ttl and key in _cache:
                cached = [dict(r, availability="cached") for r in _cache[key][1]]
                return cached, dict(provider=name, status="cached", ms=0)
        rows = []
        try:
            for r in fetch(name, query, sites, lang, searxng):
                try:
                    record = normalize(dict(r, source=name))
                except ValueError:
                    continue
                if sites and not any(matches(record["url"], s) for s in sites):
                    continue
                rows.append(record)
            with _lock:
                if len(_cache) >= 64:
                    _cache.pop(next(iter(_cache)))
                if ttl:
                    expiry = min(ttl, 300 if name == "pullpush" else 600)
                    _cache[key] = (time.monotonic() + expiry, rows)
            status = "live" if rows else "empty"
        except Unavailable as e:
            status = str(e)
        except (ValueError, KeyError, TypeError):
            status = "Invalid response or settings"
        except Exception:
            status = "Connection unavailable"
        return [dict(r, availability="live") for r in rows], dict(
            provider=name, status=status, ms=round((time.perf_counter() - start) * 1000)
        )

    docs = []
    health = []
    for rows, info in _pool.map(attempt, dict.fromkeys(providers)):
        docs.extend(rows)
        health.append(dict(info, received=len(rows)))
    return docs, health


def research(
    engine,
    query,
    *,
    providers=(),
    preview="",
    consent=False,
    searxng="",
    public_sites=None,
    supplement=(),
    embed_fresh=True,
    **options,
):
    raw, sites, _, _ = parse_query(
        (options.get("prior", "") + " " + query).strip(), options.get("domains", ())
    )
    limit = max(1, min(options.get("limit", 10), 50))
    docs = list(supplement)
    # Retain enough local candidates for deduplication and source diversity.
    pool_options = {**options, "limit": 50} if providers or docs else options
    result = engine.search(query, **pool_options)
    result.update(preview=public_preview(raw), providers=[], domains=sites)
    found = []
    if providers:
        approved_sites = (
            public_sites
            if public_sites is not None
            else parse_query(query, options.get("domains", ()))[1]
        )
        found, result["providers"] = federate(
            preview,
            providers,
            sites=approved_sites,
            lang=options.get("language") or "en",
            searxng=searxng,
            consent=consent,
        )
    if docs or found:
        # A configured local model may add missing vectors only in this short-lived index.
        dense = (
            engine.embedder if embed_fresh and found and options.get("mode") != "keyword" else None
        )
        availability = {(r["id"], r["source"]): r["availability"] for r in found}
        with Engine(embedder=dense) as tmp:
            tmp.index(found)
            if dense:
                try:
                    _embed_public(tmp)
                except Exception:
                    tmp.embedder = None
                    result["diagnostics"]["warning"] = "Fresh results use local concept vectors."
            if docs:
                fresh = {_identity(r) for r in found}
                tmp.index(r for r in docs if _identity(r) not in fresh)
            more = tmp.search(query, **pool_options)
        for item in more["items"]:
            item["availability"] = availability.get((item["id"], item["source"]), "local")
        result["items"] = more["items"] + result["items"]
    if providers or docs:
        result["items"] = _merge(result["items"], limit)
        result["comparisons"] = compare(result["items"])
    return result


def _identity(item):
    url = item.get("url") or ""
    parsed = urlsplit(url)
    host = parsed.hostname or ""
    path = parsed.path.lower()
    post = None
    if host == "reddit.com" or host.endswith(".reddit.com"):
        post = re.match(r"/(?:r/[a-z0-9_]+/)?comments/([a-z0-9]+)(?:/|$)", path)
    elif host in ("redd.it", "www.redd.it"):
        post = re.fullmatch(r"/([a-z0-9]+)/?", path)
    if post:
        return ("reddit-post", post[1])
    return (url or item.get("id"), item.get("revision", ""))


def _merge(rows, limit):
    # Keep the best ranking position, with fresh provenance for duplicate links.
    priority = {"local": 0, "cached": 1, "live": 2}
    unique = {}
    for row in sorted(rows, key=lambda r: -r["rank_score"]):
        key = _identity(row)
        if (
            key not in unique
            or priority[row["availability"]] > priority[unique[key]["availability"]]
        ):
            unique[key] = row
    ranked = list(unique.values())
    if len(ranked) <= limit or limit < 3:
        return ranked[:limit]
    # Leave room for primary sources and a community result in a mixed search.
    keep = set()
    for group in ("law", "employer", "workers"):
        for index, item in enumerate(ranked):
            if item["perspective"] == group:
                keep.add(index)
                break
    for index in range(len(ranked)):
        if len(keep) >= limit:
            break
        keep.add(index)
    return [ranked[i] for i in sorted(keep)]
