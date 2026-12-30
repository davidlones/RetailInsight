"""Command-line owner interface."""

import argparse
import json
import os
import sys
import re
from pathlib import Path
from .core import Engine
from .connector import service, openapi
from .network import Ollama, request, local_expander, cross_encoder, MAX
from .providers import research, PROVIDERS, links
from .query import public_preview, parse_query
from .feeds import Feeds, discover, strip_markup


def document(name, raw, url=""):
    if len(raw) > MAX:
        raise ValueError("Import too large")
    text = raw.decode("utf-8-sig")
    if name.endswith(".json"):
        data = json.loads(text)
        return data if isinstance(data, list) else [data]
    if name.endswith((".html", ".htm")) or url:
        text = strip_markup(text)
    return [dict(title=name, text=text, url=url, coverage="full document", source="import")]


def markdown(result):
    def escape(s):
        return re.sub(r"([\\\[\]()*_#<>!\x60|])", r"\\\1", " ".join(s.split()))

    return "# Search results\n\n" + "\n\n".join(
        "## "
        + escape(r["title"])
        + "\n\n"
        + escape(" • ".join([r["kind"], r["coverage"], r["published"] or "Date unknown"]))
        + "\n\n"
        + escape(r["text"])
        + "\n\n"
        + ("<" + r["url"] + ">" if r["url"] else "")
        for r in result["items"]
    )


def main():
    os.umask(0o077)
    p = argparse.ArgumentParser(prog="sol-search")
    p.add_argument("query", nargs="?", default="")
    p.add_argument(
        "--db",
        default=os.getenv("SOL_SEARCH_DB", str(Path.home() / ".local/state/sol-search/index.db")),
    )
    modes = p.add_mutually_exclusive_group()
    for k in ("semantic", "keyword", "hybrid"):
        modes.add_argument("--" + k, action="store_const", const=k, dest="mode")
    scope = p.add_mutually_exclusive_group()
    for k in ("web", "local", "interactive"):
        scope.add_argument("--" + k, action="store_true")
    for k in ("domain", "kind", "perspective", "provider", "index"):
        p.add_argument(
            "--" + k,
            action="append",
            default=[],
            choices=sorted(PROVIDERS) if k == "provider" else None,
        )
    for k in (
        "feed",
        "status",
        "sources",
        "explain",
        "markdown",
        "full",
        "opml",
        "refresh-due",
        "reindex",
        "embed",
        "serve",
        "openapi",
        "purge",
        "pause",
    ):
        p.add_argument("--" + k, action="store_true")
    for k in (
        "prior",
        "since",
        "until",
        "as-of",
        "language",
        "jurisdiction",
        "approve",
        "subscribe",
        "unsubscribe",
        "refresh",
        "history",
        "load-opml",
        "discover",
        "url",
        "delete",
        "label",
        "expand-model",
        "cross-encoder",
        "searxng",
    ):
        p.add_argument("--" + k, default="")
    for k, d in (
        ("limit", 10),
        ("days", 0),
        ("minutes", 360),
        ("retention", 30),
        ("port", 8789),
        ("scan", 1200),
    ):
        p.add_argument("--" + k, type=int, default=d)
    p.add_argument("--ollama", default=os.getenv("SOL_SEARCH_OLLAMA", ""))
    p.add_argument("--model", default="nomic-embed-text:latest")
    p.add_argument("--import-export", nargs=2, metavar=("TYPE", "FILE"))
    a = p.parse_args()

    def show(obj):
        print(json.dumps(obj, ensure_ascii=False, indent=2))

    if a.openapi:
        return show(openapi())
    path = Path(a.db)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    backend = Ollama(a.ollama, a.model) if a.ollama else None
    if a.serve:
        with service(path, os.getenv("SOL_SEARCH_ACCESS", ""), a.port, backend) as server:
            server.serve_forever()
        return
    if a.local and (a.refresh or a.discover or a.url or a.refresh_due or a.approve):
        p.error("Local mode excludes external access")
    with Engine(path, backend, a.scan) as engine:
        f = Feeds(engine)
        if a.import_export:
            from .imports import ingest

            kind, fname = a.import_export
            with open(fname, "rb") as src:
                show(dict(changed=ingest(engine, kind, src.read(MAX + 1))))
        if a.subscribe:
            show(
                f.subscribe(
                    a.subscribe,
                    label=a.label,
                    minutes=a.minutes,
                    retention=a.retention,
                    full=a.full,
                    enabled=not a.pause,
                )
            )
        if a.unsubscribe:
            f.remove(a.unsubscribe)
        if a.opml:
            print(f.opml())
        if a.load_opml:
            show(dict(imported=f.load(Path(a.load_opml).read_bytes())))
        if a.history:
            show(f.history(a.history))
        if a.discover:
            show(discover(a.discover))
        if a.refresh:
            show(f.refresh(a.refresh))
        if a.refresh_due:
            show(f.due())
        if a.delete:
            engine.remove([a.delete])
        if a.purge:
            show({"purged": engine.purge()})
        for fname in a.index:
            fp = Path(fname)
            if fp.stat().st_size > MAX:
                raise ValueError("Import too large")
            show(dict(changed=engine.index(document(fp.name, fp.read_bytes()))))
        if a.url:
            show(dict(changed=engine.index(document(a.url[:490], request(a.url)[2], a.url))))
        if a.reindex:
            grouped = {}
            for d, u in engine.db.execute("select payload,subscription from docs"):
                grouped.setdefault(u, []).append(json.loads(d))
            for u, docs in grouped.items():
                engine.index(docs, u, rebuild=True)
            with engine.db:
                engine.db.execute("delete from vectors where model!=?", ("concept-ngrams/1",))
        if a.embed:
            show(engine.embed())
        if a.status:
            show(engine.status())
        if a.sources:
            show(dict(providers=PROVIDERS, feeds=f.list()))
        if not a.query:
            return
        if a.interactive or a.web:
            raw, sites, _, _ = parse_query(a.query, a.domain)
            preview = public_preview(raw)
            if not a.approve:
                return show(
                    dict(
                        preview=preview,
                        domains=sites,
                        step="Pass --approve with reviewed public terms. This does not send the private question.",
                    )
                )
            if a.interactive:
                return show(links(a.approve, sites))
        result = research(
            engine,
            a.query,
            mode=a.mode or "hybrid",
            providers=(a.provider or ["wikipedia", "hn"]) if a.web else [],
            preview=a.approve,
            consent=bool(a.approve),
            searxng=a.searxng,
            domains=a.domain,
            perspectives=a.perspective,
            kinds=a.kind,
            prior=a.prior,
            jurisdiction=a.jurisdiction,
            language=a.language,
            feed=a.feed,
            days=a.days,
            since=a.since,
            until=a.until,
            as_of=a.as_of,
            limit=a.limit,
            enhance=local_expander(a.ollama, a.expand_model) if a.expand_model else None,
            rerank=cross_encoder(a.cross_encoder) if a.cross_encoder else None,
        )
        if not a.explain:
            result.pop("diagnostics")
        if a.markdown:
            print(markdown(result))
        else:
            show(result)


def run():
    try:
        main()
    except (ValueError, KeyError, OSError, RuntimeError) as exc:
        sys.exit("Operation failed. Check input and provider status. " + type(exc).__name__)
