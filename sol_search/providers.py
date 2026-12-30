"""Explicit public providers. Transport failures are isolated and results remain ephemeral."""

import concurrent.futures, html, json, re, time, threading
from urllib.parse import urlencode, quote
from .network import request, loopback, Unavailable
from .core import Engine, normalize, digest, compare
from .query import domain, public_preview, parse_query, matches

PROVIDERS = {
    "wikipedia": "Wikipedia pages",
    "commons": "Wikimedia Commons media",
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
        return json.loads(request(url + "?" + urlencode(p))[2])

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


def federate(query, providers, *, sites=(), lang="en", searxng="", consent=False, ttl=300):
    if (
        not consent
        or not query.strip()
        or len(query) > 160
        or len(sites) > 8
        or len(providers) > 7
        or not set(providers) <= set(PROVIDERS)
    ):
        raise ValueError("Review your public query and providers first")
    sites = [domain(d) for d in sites]

    def attempt(name):
        start = time.perf_counter()
        key = digest(json.dumps([name, query, sites, lang, searxng]))
        with _lock:
            for k in list(_cache):
                if _cache[k][0] < time.monotonic():
                    del _cache[k]
            if ttl and key in _cache:
                return _cache[key][1], dict(provider=name, status="cached", ms=0)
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
                    _cache[key] = (time.monotonic() + min(ttl, 600), rows)
            status = "live" if rows else "empty"
        except Unavailable as e:
            status = str(e)
        except (ValueError, KeyError, TypeError):
            status = "Invalid response or settings"
        except Exception:
            status = "Connection unavailable"
        return rows, dict(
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
    **options,
):
    raw, sites, terms, _ = parse_query(
        (options.get("prior", "") + " " + query).strip(), options.get("domains", ())
    )
    result = engine.search(query, **options)
    result.update(preview=public_preview(raw), providers=[], domains=sites)
    docs = list(supplement)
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
        docs += found
    if docs:
        with Engine() as tmp:
            tmp.index(docs)
            more = tmp.search(query, **options)
        union = sorted(more["items"] + result["items"], key=lambda r: -r["rank_score"])
        seen = set()
        items = []
        for r in union:
            k = (r["url"] or r["id"], r["revision"])
            if k not in seen:
                items.append(r)
                seen.add(k)
        result["items"] = items[: options.get("limit", 10)]
        result["comparisons"] = compare(result["items"])
    return result
