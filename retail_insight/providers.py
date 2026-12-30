"""Trusted adapters only. Data supplied by the interface never becomes a network endpoint."""

import datetime as dt
import json
import os
import re
import time
from collections import defaultdict, deque
from typing import Literal

import requests
from pydantic import Field

from . import inventory
from .research import validate_url
from .storage import Input, audit, check, now, uid

SLOTS = [
    "Enterprise inventory",
    "Me@Walmart",
    "Schedules",
    "Attendance",
    "PTO",
    "PPTO",
    "Leave administration",
    "Sedgwick",
    "Associate Relations",
    "Ethics",
    "Corporate policies",
    "Corporate training",
    "Equipment maintenance",
    "Product information",
    "Store maps",
    "Enterprise authentication",
    "Alternative employer",
]
SAMPLES = {
    "get_schedule": {"next_shift": "Saturday 10 am – 6 pm", "area": "Home goods"},
    "get_attendance": {"occurrences": 1, "as_of": "Fictional week 4"},
    "get_pto_balance": {"hours": 18.5},
    "get_ppto_balance": {"hours": 6.25},
    "get_leave_status": {"case": "DEMO-L1", "status": "Awaiting documentation"},
    "get_case_status": {"case": "DEMO-C1", "status": "Review queued"},
}
CAPS = list(SAMPLES) + ["search_inventory", "search_product", "lookup_sku", "lookup_upc"]


class Provider(Input):
    id: str = Field(default="", pattern="^[a-zA-Z0-9_-]{0,64}$")
    name: str = Field(min_length=2, max_length=80)
    employer: str = Field(min_length=2, max_length=64)
    type: str
    adapter: Literal["synthetic", "pending"] = "synthetic"
    documentation: str = ""
    base_url: str = ""
    capabilities: list[str] = Field(default_factory=lambda: CAPS.copy(), max_length=30)
    authentication: Literal["none", "OAuth2", "mTLS", "server token"] = "none"
    credential_reference: str = Field(default="", pattern="^[A-Z_][A-Z_0-9]{1,63}$|^$")
    mapping: dict[str, str] = Field(default_factory=dict, max_length=50)
    classification: str = "Synthetic"
    scopes: str = "read"
    timeout: int = Field(default=5, ge=1, le=30)
    rate: int = Field(default=60, ge=1, le=300)
    enabled: bool = False


def all_providers(db):
    return [json.loads(x[0]) for x in db.execute("select body from providers")]


def install(db, p, actor):
    check(p.type in SLOTS, "Unknown provider type")
    check(
        all(
            re.fullmatch("[A-Za-z][A-Za-z_0-9]{0,63}", v)
            for pair in p.mapping.items()
            for v in pair
        ),
        "Map plain field names only.",
    )
    check(
        all(re.fullmatch("[a-z][a-z0-9_]{1,63}", c) for c in p.capabilities), "Invalid capability"
    )
    validate_url(p.base_url)
    validate_url(p.documentation)
    if p.adapter == "pending":
        check(not p.enabled, "Trusted adapter installation required.")
    else:
        check(set(p.capabilities) <= set(CAPS), "Capability not supported by simulator.")
    if p.enabled:
        check(
            not any(
                x["enabled"]
                and x["id"] != p.id
                and x["employer"] == p.employer
                and set(x["capabilities"]) & set(p.capabilities)
                for x in all_providers(db)
            ),
            "A provider is already enabled for this employer and capability.",
        )
    p.id = p.id or uid()
    v = dict(**p.model_dump(), sync="Not tested", last_success=None, error="")
    store(db, v)
    audit(db, actor, "configure provider", p.id)
    return v


def store(db, v):
    db.execute("insert or replace into providers values(?,?)", (v["id"], json.dumps(v)))


def defaults(db):
    if not all_providers(db):
        for employer in ["Walmart", "Maple Market"]:
            install(
                db,
                Provider(
                    name=employer + " demo",
                    employer=employer,
                    type=SLOTS[0] if employer == "Walmart" else SLOTS[-1],
                    enabled=True,
                ),
                "installer",
            )


def test(db, id):
    p = next((x for x in all_providers(db) if x["id"] == id), None)
    check(p, "Unknown adapter")
    if p["adapter"] == "synthetic":
        p.update(
            sync="SIMULATED",
            last_success=now(),
            error="",
            sample={"product_count": len(inventory.ITEMS), "employer": p["employer"]},
        )
    else:
        p.update(
            sync="CONFIGURATION REQUIRED",
            error="Trusted server adapter and consent required. No request sent.",
        )
    store(db, p)
    return p


usage = defaultdict(deque)


def execute(db, employer, capability, query="", similar=""):
    p = next(
        (
            x
            for x in all_providers(db)
            if x["employer"] == employer and x["enabled"] and capability in x["capabilities"]
        ),
        None,
    )
    if not p or p["adapter"] != "synthetic":
        return dict(status="CONFIGURATION REQUIRED", error="No enabled adapter for this capability")
    bucket = usage[p["id"]]
    tick = time.monotonic()
    while bucket and bucket[0] < tick - 60:
        bucket.popleft()
    check(len(bucket) < p["rate"], "Provider rate limit. Try again shortly.")
    bucket.append(tick)
    if capability in SAMPLES:
        rows = [SAMPLES[capability].copy()]
        if employer != "Walmart" and capability == "get_schedule":
            rows[0]["area"] = "Customer service"
    else:
        rows = inventory.search(query, similar)
        if capability in ["lookup_sku", "lookup_upc"]:
            rows = [x for x in rows if x[capability[7:]].lower() == query.lower()]

    def mapped(row):
        return {p["mapping"].get(k, k): v for k, v in row.items()}

    return dict(
        status="SIMULATED", employer=employer, items=[mapped(r) for r in rows], provider=p["name"]
    )


class Community(Input):
    subreddit: str = Field(default="retail", pattern=r"^[A-Za-z0-9_]{2,21}$")
    query: str = Field(min_length=1, max_length=140)
    start: dt.date | None = None
    end: dt.date | None = None
    sort: Literal["new", "relevance", "top"] = "relevance"
    live: bool = False
    consent: bool = False


def reddit(q):
    check(not q.start or not q.end or q.start <= q.end, "Date order is reversed")
    if q.live:
        check(
            q.consent
            and os.getenv("RI_REDDIT_APPROVED") == "yes"
            and os.getenv("RI_REDDIT_TOKEN")
            and os.getenv("RI_REDDIT_AGENT"),
            "Approved Reddit API access and explicit consent required.",
        )
        with requests.Session() as s:
            s.trust_env = False
            r = s.get(
                "https://oauth.reddit.com/r/" + q.subreddit + "/search",
                params={
                    "q": q.query,
                    "restrict_sr": "true",
                    "sort": q.sort,
                    "limit": 50,
                    "type": "link",
                },
                headers={
                    "User-Agent": os.environ["RI_REDDIT_AGENT"],
                    "Authorization": "Bearer " + os.environ["RI_REDDIT_TOKEN"],
                },
                timeout=7,
                allow_redirects=False,
            )
            check(r.status_code == 200, "Reddit unavailable")
            rows = []
            for item in r.json()["data"]["children"]:
                x = item["data"]
                if not x["permalink"].startswith("/r/"):
                    continue
                rows.append(
                    dict(
                        title=x["title"],
                        discussion=x.get("selftext", "")[:400],
                        permalink="https://www.reddit.com" + x["permalink"],
                        date=dt.datetime.fromtimestamp(x["created_utc"], dt.timezone.utc)
                        .date()
                        .isoformat(),
                    )
                )
    else:
        rows = [
            dict(title=t, discussion=b, date=d, permalink="#sample-" + str(j))
            for j, (t, b, d) in enumerate(
                [
                    (
                        "Attendance point after PPTO",
                        "I compared my confirmation with the scheduled minutes and asked for a review.",
                        "2026-04-01",
                    ),
                    (
                        "Safety report and schedule change",
                        "I saved the before and after schedules and listed who was there.",
                        "2026-04-15",
                    ),
                    (
                        "Taking leave to care for a parent",
                        "I wrote down who explained the absence line and who handled leave.",
                        "2026-03-18",
                    ),
                    (
                        "Discussing wages with coworkers",
                        "I asked for the exact written rule.",
                        "2026-06-02",
                    ),
                ]
            )
            if any(w in (t + " " + b).lower() for w in q.query.lower().split())
        ]
        if q.sort == "new":
            rows.sort(key=lambda x: x["date"], reverse=True)
        if q.sort == "top":
            rows.reverse()
    return dict(
        status="Live • anecdotal" if q.live else "SIMULATED • fictional discussions",
        subreddit=q.subreddit,
        items=[
            x
            for x in rows
            if (not q.start or str(q.start) <= x["date"]) and (not q.end or str(q.end) >= x["date"])
        ],
    )
