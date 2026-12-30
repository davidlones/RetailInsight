import datetime as dt
import json
import math
import re
import time
from typing import Literal

from pydantic import Field

from . import conversation, labor, models
from .storage import TODAY, Input, Record, check, records


class Question(Input):
    question: str = Field(min_length=1, max_length=1500)
    employer: str = Field(default="Walmart", max_length=64)
    jurisdiction: Literal["US", "TX"] = "US"
    as_of: dt.date | None = None
    authority: str = ""
    budget: int = Field(default=1500, ge=240, le=4000)
    large_text: bool = False
    model: bool = False
    overlay: Record | None = None


class Assistance(Question):
    prior: list[conversation.Turn] = Field(default_factory=list, max_length=12)
    local_date: dt.date | None = None


def words(text):
    skip = set(
        "i to my that it from this can about have some what a when an the which and in its open even from like store after doing did these would could about because all nothing even off for is i me did of with on will at are by there be who do please or how should need".split()
    )
    return [w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in skip]


def terms(text):
    return [s.strip().lower() for s in text.split(",") if s.strip()]


def exclude(x, q, day, auths):
    if x["deleted"] or not x["enabled"]:
        return "withdrawn"
    if x["approval"] != "approved":
        return "unapproved"
    if x["employer"] not in ("*", q.employer):
        return "other employer"
    if x["jurisdiction"] not in ("US", q.jurisdiction):
        return "other jurisdiction"
    if auths and x["authority"] not in auths:
        return "authority filter"
    if (x["effective_from"] or "") > day:
        return "not effective yet"
    if (x["effective_until"] or "9999-12-31") < day:
        return "outside effective dates"
    if (x["expires"] or "9999-12-31") < TODAY():
        return "expired"
    if (
        q.as_of
        and q.as_of.isoformat() != TODAY()
        and not (x["effective_from"] or x["effective_until"])
    ):
        return "effective dates unknown"
    if any(t in q.question.lower() for t in terms(x["exclusions"])):
        return "exclusion match"
    return ""


def tokens(s):
    return math.ceil(len(s.encode()) / 3)


def search(db, q: Question, allowed=(), paths=None):
    start = time.monotonic()
    day = q.as_of.isoformat() if q.as_of else TODAY()
    auths = set(allowed)
    if q.authority:
        auths = auths.intersection([q.authority]) or {"none"} if allowed else {q.authority}
    if paths is None:
        paths = labor.match(q.question)
    seeds = list(dict.fromkeys(i for p in paths[:3] for i in p.sources.split()))
    if paths and paths[0].label == "Collective activity":
        seeds = (
            ["F17", "F11", "F12", "C04"]
            if re.search("wage|pay|earn", q.question, re.I)
            else ["F11", "F12", "C04"]
        )
    if re.search("texas|twc", q.question, re.I) and q.jurisdiction == "TX":
        if re.search("discrimin|harass", q.question, re.I):
            seeds.insert(0, "T03")
        if re.search("appeal", q.question, re.I) and re.search("wage", q.question, re.I):
            seeds.insert(0, "T01")
    if re.search(r"\b(technical|safety) data sheet|chemical|safety label", q.question, re.I):
        seeds.insert(0, "S05")
    if re.search("deadline", q.question, re.I) and re.search("eeoc|discrim", q.question, re.I):
        seeds.insert(0, "F10")
    if re.search("contact|who.*call|phone|hotline|number", q.question, re.I):
        for contact in ["C01", "C02", "C03", "C04", "W04"]:
            if contact in seeds:
                seeds.insert(0, contact)
                break
    if re.search(r"\bfile.*charge|charge of discrimination", q.question, re.I):
        seeds.insert(0, "F09")
    if re.search("intermittent|recurring (leave|absence)", q.question, re.I):
        seeds.insert(0, "F19")
    docs = records(db, day)
    preview = None
    if q.overlay:
        preview = q.overlay.model_dump(mode="json")
        preview.update(approval="approved", id=preview["id"] or "sandbox", reviewer="Preview only")
        docs[preview["id"]] = preview
    excluded = {}
    for i, x in docs.items():
        why = exclude(x, q, day, auths)
        if why:
            excluded[i] = why
    model = models.model_names(db)["embedding"]
    kw = words(q.question)[:30]
    fts = " OR ".join('"' + w + '"' for w in set(kw))
    lexical = (
        [
            r[0]
            for r in db.execute(
                "select rowid from terms where terms match ? order by rank limit 500", (fts,)
            )
        ]
        if fts
        else []
    )
    lex = {id: rank for rank, id in enumerate(lexical)}
    vec = []
    try:
        if (
            model != "disabled"
            and db.execute("select 1 from vectors where model=? limit 1", (model,)).fetchone()
        ):
            vec = models.embed(model, [q.question], True)[0]
    except Exception:
        pass
    candidates = []

    def add(x, n, text, lexrank, sim):
        i = x["id"]
        hot = any(
            re.search(r"(?<!\w)" + re.escape(t) + r"(?!\w)", q.question.lower())
            for t in terms(x["keywords"])
        )
        semantic = bool(x["semantic"]) and sim >= 0.54
        exact = i.lower() in kw or q.question.lower() == x["title"].lower()
        pinned = i in seeds
        if paths and not (
            pinned
            or exact
            or (hot and i.startswith("K"))
            or semantic
            or x is preview
            or i.startswith("K")
        ):
            return
        if not (hot or exact or pinned or semantic or lexrank is not None or sim >= 0.59):
            return
        score = 5 if exact else 0
        if pinned:
            score += 2 / (1 + seeds.index(i) * 0.2)
        if hot:
            score += 0.42
        if semantic:
            score += 0.32
        if lexrank is not None:
            score += 3 / (16 + lexrank)
        score += x["priority"] / 600
        candidates.append(
            dict(
                id=i,
                seq=n,
                text=text,
                title=x["title"],
                score=score,
                semantic=round(sim, 4),
                direct=hot or pinned or semantic or exact,
                url=x["url"],
                authority=x["authority"],
                version=x["version"],
                revision=x["revision"],
                publisher=x["publisher"],
                historical=x["historical"],
                verified=x["verified"],
                preview=x is preview,
            )
        )

    for r in db.execute(
        "select c.*,v.vec from chunks c left join vectors v on v.hash=c.hash and v.model=?",
        (model,),
    ):
        x = docs.get(r["id"])
        if not x or r["id"] in excluded or r["rev"] != x["revision"] or x is preview:
            continue
        sim = models.cosine(vec, models.unpack(r["vec"])) if vec and r["vec"] else 0
        add(x, r["seq"], r["body"], lex.get(r["rowid"]), sim)
    if preview and preview["id"] not in excluded:
        body = preview["summary"] + " " + preview["passages"]
        sim = 0
        if vec:
            try:
                sim = models.cosine(
                    vec,
                    models.embed(
                        model, [preview["title"] + " " + preview["semantic"] + " " + body]
                    )[0],
                )
            except Exception:
                pass
        add(
            preview,
            0,
            body[:900],
            0 if set(kw) & set(words(body + " " + preview["title"])) else None,
            sim,
        )
    for j, h in enumerate(sorted(candidates, key=lambda r: -r["semantic"])):
        if h["semantic"] > 0:
            h["score"] += 3 / (16 + j)
        h["score"] = round(h["score"], 5)
    hits = []
    used = set()
    for h in sorted(candidates, key=lambda r: (-r["score"], r["seq"])):
        if h["id"] in used:
            continue
        hits.append(h)
        used.add(h["id"])
        if len(hits) == 5:
            break
    direct = []
    payload = dict(
        question=q.question,
        employer=q.employer,
        jurisdiction=q.jurisdiction,
        as_of=day,
        accessibility="large text" if q.large_text else "standard",
        direct=direct,
        evidence=[],
    )

    def encode():
        return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))

    check(tokens(encode()) <= q.budget, "Increase context budget or shorten the question.")
    for h in hits:
        i = h["id"]
        x = docs[i]
        if h["direct"]:
            text = x["summary"].encode()[: x["budget"] * 3].decode(errors="ignore")
            direct.append(dict(id=i, text=text, tokens=tokens(text)))
            if tokens(encode()) > q.budget:
                direct.pop()
        payload["evidence"].append(
            {k: h[k] for k in ("id", "title", "authority", "version", "historical", "text")}
        )
        if tokens(encode()) > q.budget:
            payload["evidence"].pop()
            h["omitted"] = "budget"
    for i in docs:
        if i not in used:
            excluded.setdefault(i, "below top five or no activation")
    evidence = encode()
    result = dict(
        hits=hits,
        direct=direct,
        excluded=excluded,
        evidence=evidence,
        tokens=tokens(evidence),
        budget=q.budget,
        semantic=bool(vec),
        ms=round((time.monotonic() - start) * 1000),
    )
    if q.model and hits and payload["evidence"] and not preview:
        result["inference"] = models.generate(db, evidence)
    return result


def assist(db, q):
    from .directory import next_steps

    turns, text = conversation.messages(q)
    paths = conversation.route(turns, text)
    path = (paths or [labor.GENERAL])[0]
    query = q.model_copy(update={"question": text})
    result = search(db, query, paths=paths)
    support = any(h["id"] in path.sources.split() for h in result["hits"])
    step = path.step
    actions = next_steps(path, conversation.details(turns), q, result) if support else []
    if actions and path.label == "Family caregiving":
        step = "I’m sorry you’re dealing with this. Here are two separate steps for your shift."
    if (
        not support
        and paths
        and path.label
        not in ["Exit obstruction", "Equipment hazard", "Workplace safety", "Employment records"]
    ):
        step = "I have no matching verified guidance for this scope. Ask for the current written process and verify any deadlines promptly."
    return dict(
        **result,
        topics=[p.label for p in paths[:4]] or [path.label],
        reported=text,
        step=step,
        actions=actions,
        **conversation.compose(path, turns),
        limits="Eligibility, deadlines and approval depend on your situation. Nothing has been submitted.",
    )
