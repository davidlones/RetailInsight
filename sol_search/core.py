"""SQLite corpus. Only explicit indexing writes documents. Search never stores prompts."""

from __future__ import annotations
import datetime as dt, hashlib, json, re, sqlite3, time
from pathlib import Path
from urllib.parse import urlsplit, parse_qsl
from .query import SYN, cosine, day, expand, matches, parse_query, related, tokens, vector, words

TYPES = {
    "legislation": "law",
    "regulation": "law",
    "government guidance": "law",
    "judicial decision": "law",
    "employer policy": "employer",
    "corporate communication": "employer",
    "academic research": "other",
    "journalism": "other",
    "professional commentary": "other",
    "firsthand experience": "workers",
    "secondhand report": "workers",
    "unverified claim": "other",
    "user evidence": "other",
    "community link": "workers",
    "reference": "other",
    "technical documentation": "other",
    "media": "other",
}
MODEL = "concept-ngrams/1"


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()


def clean_url(url):
    u = urlsplit(url)
    if (
        u.scheme != "https"
        or not u.hostname
        or u.username is not None
        or u.port not in (None, 443)
        or re.search(r"[\s\\<>\x00-\x1f]", url)
        or len(url) > 1800
    ):
        raise ValueError("A public HTTPS source URL is required")
    if u.fragment or any(
        re.search(r"(?:token|key|auth|session|sig|secret|credential|pass|invite|code)", k, re.I)
        for k, _ in parse_qsl(u.query, keep_blank_values=True)
    ):
        raise ValueError("Remove private link parameters")
    return url


def normalize(doc):
    rec = {
        k: str(doc.get(k) or "")
        for k in (
            "title",
            "text",
            "url",
            "kind",
            "published",
            "retrieved",
            "revision",
            "jurisdiction",
            "language",
            "publisher",
            "source",
            "coverage",
            "parent",
            "thread",
            "expires",
            "id",
            "effective",
            "until",
        )
    }
    if not rec["title"].strip() or len(rec["title"]) > 500 or len(rec["text"]) > 120000:
        raise ValueError("Check source length")
    if rec["url"]:
        clean_url(rec["url"])
    for field in ("thread", "parent"):
        if rec[field] and "://" in rec[field]:
            clean_url(rec[field])
    rec["kind"] = rec["kind"] or "user evidence"
    if rec["kind"] not in TYPES:
        raise ValueError("Unknown evidence classification")
    if rec["url"] and matches(rec["url"], "reddit.com") and TYPES[rec["kind"]] != "workers":
        rec["kind"] = "community link"
    rec["perspective"] = TYPES[rec["kind"]]
    rec["coverage"] = rec["coverage"] or "snippet"
    if rec["coverage"] not in (
        "link",
        "snippet",
        "summary",
        "full document",
        "feed excerpt",
        "feed text",
        "metadata",
    ):
        raise ValueError("Unknown coverage")
    for k in ("published", "expires", "effective", "until"):
        if rec[k]:
            day(rec[k])
    rec["source"] = rec["source"] or "local"
    rec["retrieved"] = rec["retrieved"] or now()
    rec["id"] = (
        rec["id"]
        or digest((rec["url"] or rec["title"] + "|" + rec["text"]) + "|" + rec["revision"])[:20]
    )
    rec["domain"] = urlsplit(rec["url"]).hostname or "local"
    return rec


def split(text):
    # Overlapping fixed windows adapted from the local ingest implementation.
    for i in range(0, max(1, len(text)), 1350):
        yield text[i : i + 1500]
        if i + 1500 >= len(text):
            break


class Engine:
    def __init__(self, path=":memory:", embedder=None, limit=1200, readonly=False):
        self.embedder = embedder
        self.limit = min(5000, max(50, limit))
        self.path = str(path)
        self.readonly = readonly
        self.db = sqlite3.connect(
            Path(path).resolve().as_uri() + "?mode=ro" if readonly else self.path,
            uri=readonly,
            timeout=4,
        )
        self.cache_hits = self.generated = 0
        if not readonly:
            self.db.executescript("""
        PRAGMA secure_delete=ON;
        CREATE TABLE IF NOT EXISTS docs(id TEXT PRIMARY KEY, payload TEXT, fingerprint TEXT, subscription TEXT);
        CREATE VIRTUAL TABLE IF NOT EXISTS chunks USING fts5(id UNINDEXED, pos UNINDEXED, title, body, hash UNINDEXED, tokenize='unicode61 remove_diacritics 2');
        CREATE TABLE IF NOT EXISTS vectors(hash TEXT, model TEXT, body TEXT, PRIMARY KEY(hash,model));
        CREATE TABLE IF NOT EXISTS feeds(url TEXT PRIMARY KEY, config TEXT);
        CREATE TABLE IF NOT EXISTS events(url TEXT, checked TEXT, status TEXT, count INTEGER);
        """)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.db.close()

    def status(self):
        return dict(
            documents=self.db.execute("select count(*) from docs").fetchone()[0],
            chunks=self.db.execute("select count(*) from chunks").fetchone()[0],
            models=dict(self.db.execute("select model,count(*) from vectors group by model")),
            generated=self.generated,
            cache_hits=self.cache_hits,
            subscriptions=self.db.execute("select count(*) from feeds").fetchone()[0],
        )

    def _cache(self, h, txt):
        if self.db.execute("select 1 from vectors where hash=? and model=?", (h, MODEL)).fetchone():
            self.cache_hits += 1
            return
        self.db.execute("insert into vectors values(?,?,?)", (h, MODEL, json.dumps(vector(txt))))
        self.generated += 1

    def _prune(self):
        self.db.execute("delete from vectors where hash not in (select hash from chunks)")

    def remove(self, ids):
        with self.db:
            for key in ids:
                self.db.execute("delete from docs where id=?", (key,))
                self.db.execute("delete from chunks where id=?", (key,))
            self._prune()

    def index(self, documents, subscription="", rebuild=False):
        changed = 0
        with self.db:
            for d in documents:
                r = normalize(d)
                key = r["id"]
                fingerprint = digest(
                    json.dumps({k: v for k, v in r.items() if k != "retrieved"}, sort_keys=True)
                )
                old = self.db.execute(
                    "select fingerprint, subscription from docs where id=?", (key,)
                ).fetchone()
                if old and old[1] != subscription:
                    raise ValueError("Conflicting document identifier")
                if old and old[0] == fingerprint and not rebuild:
                    self.cache_hits += 1
                    continue
                self.db.execute(
                    "insert or replace into docs values(?,?,?,?)",
                    (key, json.dumps(r), fingerprint, subscription),
                )
                self.db.execute("delete from chunks where id=?", (key,))
                for pos, body in enumerate(split(r["text"])):
                    text = r["title"] + " " + body
                    h = digest(text)
                    self.db.execute(
                        "insert into chunks values(?,?,?,?,?)", (key, pos, r["title"], body, h)
                    )
                    self._cache(h, text)
                changed += 1
            self._prune()
        return changed

    def embed(self, batch=4):
        if not self.embedder:
            raise ValueError("Set a local embedding backend")
        model = self.embedder.version
        while True:
            rows = self.db.execute(
                """select distinct hash,title||' '||body from chunks where hash not in
            (select hash from vectors where model=?) limit ?""",
                (model, max(1, min(batch, 12))),
            ).fetchall()
            if not rows:
                break
            v = self.embedder([x[1] for x in rows], False)
            if len(rows) != len(v):
                raise ValueError("Incomplete embedding response")
            with self.db:
                self.db.executemany(
                    "insert or replace into vectors values(?,?,?)",
                    [(x[0], model, json.dumps(a)) for x, a in zip(rows, v)],
                )
            self.generated += len(v)
        return self.status()

    def purge(self):
        today = now()[:10]
        ids = [
            i
            for i, p in self.db.execute("select id,payload from docs")
            if (json.loads(p).get("expires") or "9999") < today
        ]
        if ids:
            self.remove(ids)
        return len(ids)

    def search(
        self,
        query,
        *,
        prior="",
        mode="hybrid",
        domains=(),
        perspectives=(),
        kinds=(),
        jurisdiction="",
        since="",
        until="",
        days=0,
        as_of="",
        feed=False,
        language="",
        limit=10,
        rerank=None,
        enhance=None,
    ):
        started = time.perf_counter()
        if mode not in ("semantic", "keyword", "hybrid"):
            raise ValueError("Unknown search mode")
        today = now()[:10]
        since = day(since)
        until = day(until)
        as_of = day(as_of)
        if days:
            since = max(since, (dt.date.today() - dt.timedelta(days=int(days))).isoformat())
        raw, sites, terms, accept = parse_query((prior + " " + query).strip(), domains)
        expanded = expand(terms)
        if enhance:
            try:
                expanded = list(dict.fromkeys(expanded + tokens(enhance(raw))[:8]))
            except Exception:
                pass
        logical = bool(re.search(r"\b(?:AND|OR|NOT)\b|[()]", raw))
        lexical = {}
        if terms:
            match = " OR ".join('"' + w + '"' for w in (terms if mode == "keyword" else expanded))
            lexical = dict(
                self.db.execute(
                    "select rowid,-bm25(chunks,0,0,3,1,0) from chunks where chunks match ? order by rank",
                    (match,),
                )
            )
        model = MODEL
        qv = vector(" ".join(terms))
        warning = ""
        if mode != "keyword" and self.embedder and terms:
            try:
                version = self.embedder.version
                if self.db.execute(
                    "select 1 from vectors where model=? limit 1", (version,)
                ).fetchone():
                    dense = self.embedder([" ".join(terms)], True)[0]
                    model = version
                else:
                    warning = "Dense index absent. Using local concept vectors."
            except Exception:
                warning = "Dense model offline. Using local concept vectors."
        candidates = {}
        cache = {}
        cs = set()
        # Keep lexical hits even when the bounded scan cannot cover a very large corpus.
        # Bound expensive vector reads after document-level filters.
        import itertools

        ordered = iter(lexical)
        if mode != "keyword" or not terms or logical:
            ordered = itertools.chain(
                ordered,
                (
                    row[0]
                    for row in self.db.execute("select rowid from chunks order by rowid desc")
                    if row[0] not in lexical
                ),
            )
        scanned = 0
        for rid in ordered:
            if scanned >= self.limit:
                break
            chunk = self.db.execute(
                "select id,pos,body,hash from chunks where rowid=?", (rid,)
            ).fetchone()
            if not chunk:
                continue
            key, pos, body, h = chunk
            if key not in cache:
                cache[key] = json.loads(
                    self.db.execute("select payload from docs where id=?", (key,)).fetchone()[0]
                )
            r = cache[key]
            if sites and not any(matches(r["url"], s) for s in sites):
                continue
            if (
                perspectives
                and r["perspective"] not in perspectives
                or kinds
                and r["kind"] not in kinds
            ):
                continue
            if (
                jurisdiction
                and r["jurisdiction"] != jurisdiction
                or language
                and r["language"] != language
            ):
                continue
            if feed and r["source"] != "feed":
                continue
            date = r["published"][:10]
            if (since or until) and (not date or date < since or (until and date > until)):
                continue
            if r["expires"] and r["expires"][:10] < today:
                continue
            if as_of and ((r["effective"] or date) > as_of or (r["until"] or "9999") < as_of):
                continue
            if not accept(r["title"] + " " + r["text"]):
                continue
            scanned += 1
            score = 0
            basis = MODEL
            if mode != "keyword" and terms:
                vs = dict(
                    self.db.execute(
                        "select model,body from vectors where hash=? and model in (?,?)",
                        (h, MODEL, model),
                    )
                )
                if model != MODEL and model in vs:
                    score = cosine(dense, json.loads(vs[model]))
                    basis = model
                else:
                    score = cosine(qv, json.loads(vs[MODEL]))
                cs.add(h)
            textwords = set(tokens(r["title"] + " " + body))
            overlap = len(textwords.intersection(terms))
            if (
                terms
                and not logical
                and (mode == "semantic" or rid not in lexical)
                and score < (0.54 if basis != MODEL else 0.095)
                and not overlap
            ):
                continue
            if mode == "semantic" and terms and not logical and score <= 0:
                continue
            lex = lexical.get(rid, 0)
            obj = dict(
                r,
                text=body[:800],
                chunk=pos,
                bm25=round(lex, 6),
                similarity=round(score, 4),
                model=basis if mode != "keyword" else None,
                matched=sorted(textwords.intersection(terms)),
            )
            weight = (overlap, score, lex)
            if key not in candidates or weight > candidates[key][0]:
                candidates[key] = (weight, obj)
        rows = [x[1] for x in candidates.values()]
        for r in rows:
            age = (
                max(0, (dt.date.today() - dt.date.fromisoformat(r["published"][:10])).days)
                if r["published"]
                else None
            )
            r.update(
                freshness_days=age,
                relevance=0,
                confidence="unassessed",
                corroboration="unverified",
                topic=next(
                    (SYN[w][0] for w in tokens(r["title"] + " " + r["text"]) if w in SYN), "other"
                ),
            )
        for metric in (
            ["bm25", "similarity"]
            if mode == "hybrid"
            else ["bm25" if mode == "keyword" else "similarity"]
        ):
            for rank, r in enumerate(sorted(rows, key=lambda x: -x[metric]), 1):
                if r[metric] > 0:
                    r["relevance"] += 1 / (30 + rank)
        for r in rows:
            r["relevance"] = round(
                r["relevance"] + 0.015 * len(r["matched"]) / max(len(terms), 1), 6
            )
        rows.sort(key=lambda x: -x["relevance"])
        if rerank and rows:
            pool = rows[:20]
            vals = rerank(raw, [x["title"] + " " + x["text"] for x in pool])
            for r, v in zip(pool, vals):
                r["cross_encoder"] = float(v)
            rows[: len(pool)] = sorted(pool, key=lambda r: -r["cross_encoder"])
        out = []
        sets = []
        dups = 0
        domain_counts = {}
        urls = set()
        for r in rows:
            bag = set(words(r["title"] + " " + r["text"]))
            key = (r["url"] or r["id"], r["revision"])
            fingerprint = digest((r["title"] + " " + r["text"]).casefold())
            if key in urls or any(
                (
                    fingerprint == previous
                    or (len(bag) > 6 and len(bag & old) / max(len(old | bag), 1) >= 0.88)
                )
                and r["perspective"] == perspective
                and rev == r["revision"]
                for old, rev, previous, perspective in sets
            ):
                dups += 1
                continue
            urls.add(key)
            sets.append((bag, r["revision"], fingerprint, r["perspective"]))
            repeats = domain_counts.get(r["domain"], 0)
            domain_counts[r["domain"]] = repeats + 1
            age = r["freshness_days"]
            r["rank_score"] = round(
                (r.get("cross_encoder", r["relevance"]))
                - min(3, repeats) * 0.0015
                + (0.001 / (1 + age / 180) if age is not None else 0),
                6,
            )
            out.append(r)
            if len(out) >= max(100, limit * 4):
                break
        out.sort(key=lambda r: -r["rank_score"])
        out = out[: max(1, min(limit, 50))]
        return dict(
            items=out,
            related=related(terms),
            comparisons=compare(out),
            diagnostics=dict(
                mode=mode,
                model=model if mode != "keyword" else None,
                domains=sites,
                terms=terms,
                expansion=expanded,
                entities=sorted(
                    {w for w in raw.split() if w.isupper() and w not in ("AND", "OR", "NOT")}
                ),
                cached_vectors=len(cs),
                candidates=len(rows),
                duplicates=dups,
                scan_limit=self.limit,
                warning=warning,
                latency_ms=round(1000 * (time.perf_counter() - started), 2),
            ),
        )


def compare(items):
    notes = []
    for i, a in enumerate(items):
        for b in items[:i]:
            if a["url"] and a["url"] == b["url"] and a["revision"] != b["revision"]:
                reason = "Different revisions. Compare the dates and wording."
            elif (
                a["topic"] != "other"
                and a["topic"] == b["topic"]
                or len(set(a["matched"]) & set(b["matched"])) >= 2
            ):
                negative = lambda r: bool(
                    set(tokens(r["text"] + " " + r["title"]))
                    & {
                        "denied",
                        "not",
                        "never",
                        "refused",
                        "prohibited",
                        "blocked",
                        "rejected",
                        "unable",
                        "failed",
                    }
                )
                if negative(a) != negative(b):
                    reason = "Possible disagreement. Check scope, dates and negative wording."
                elif (
                    "workers" in (a["perspective"], b["perspective"])
                    and a["perspective"] != b["perspective"]
                ):
                    reason = "Compare the reported experience with the published procedure."
                else:
                    continue
            else:
                continue
            notes.append(dict(ids=[b["id"], a["id"]], prompt=reason))
            if len(notes) >= 4:
                return notes
    return notes
