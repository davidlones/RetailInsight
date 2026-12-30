import datetime as dt
import hashlib
import json
import os
import secrets
import sqlite3
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, model_validator

ROOT = Path(__file__).resolve().parent
HOME = Path(os.environ.get("RETAIL_STATE", Path.home() / ".local/state/retail-insight"))


def TODAY():
    return dt.datetime.now(dt.timezone.utc).date().isoformat()


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def sha(s):
    return hashlib.sha256(s.encode()).hexdigest()


def uid():
    return secrets.token_urlsafe(18)


def dataset(name):
    return json.loads((ROOT / "data" / (name + ".json")).read_text())


def check(ok, reason="Invalid or expired request"):
    if not ok:
        raise ValueError(reason)


def https(url):
    if not url:
        return ""
    x = urlsplit(url)
    check(
        x.scheme == "https"
        and x.hostname
        and not x.username
        and not x.password
        and not x.port
        and not any(c.isspace() or c in '\\<>"' for c in url),
        "Use a plain public HTTPS link without credentials or port.",
    )
    return url


def database():
    db = sqlite3.connect(HOME / "store.db", timeout=8)
    db.row_factory = sqlite3.Row
    db.execute("pragma foreign_keys=on")
    return db


def get(db, key, default=None):
    r = db.execute("select value from settings where key=?", (key,)).fetchone()
    return json.loads(r[0]) if r else default


def put(db, key, val):
    db.execute("insert or replace into settings values(?,?)", (key, json.dumps(val)))


def audit(db, actor, action, target, comment=""):
    db.execute(
        "insert into audit values(?,?,?,?,?)", (now(), actor, action, target, comment[:1000])
    )


def init():
    HOME.mkdir(mode=0o700, parents=True, exist_ok=True)
    with database() as db:
        db.execute("pragma journal_mode=WAL")
        db.executescript((ROOT / "schema.sql").read_text())
        for r in dataset("sources"):
            if not r["enabled"]:
                continue
            if db.execute("select 1 from revisions where id=?", (r["source_id"],)).fetchone():
                continue
            d = Record(
                id=r["source_id"],
                title=r["title"],
                summary=r["summary"],
                passages=r["summary"],
                url=r["url"],
                employer=r["employer"],
                jurisdiction=r["jurisdiction"],
                keywords=", ".join(r["tags"]),
                version=r["version"],
                authority=r["authority"],
                publisher=r["publisher"],
                reviewer="Retail Insight editorial review",
                approval="approved",
                historical=r["review_status"] == "historical",
                verified=r["last_verified"],
                priority=55,
            )
            save(db, d, "editor", "initial")
        db.execute("pragma user_version=1")


class Input(BaseModel):
    model_config = ConfigDict(
        extra="forbid", str_strip_whitespace=True, str_max_length=2048, allow_inf_nan=False
    )


class Record(Input):
    id: str = Field(default="", pattern="^[a-zA-Z0-9_-]{0,48}$")
    title: str = Field(min_length=2, max_length=160)
    summary: str = Field(min_length=2, max_length=2400)
    passages: str = Field(default="", max_length=50000)
    url: str = ""
    publisher: str = "Workspace"
    version: str = Field(default="1", max_length=80)
    employer: str = "*"
    jurisdiction: Literal["TX", "US"] = "US"
    authority: Literal[
        "reference",
        "employer",
        "legislation",
        "regulation",
        "agency",
        "community",
        "developer",
        "contribution",
    ] = "contribution"
    keywords: str = ""
    semantic: str = ""
    exclusions: str = ""
    priority: int = Field(default=50, ge=0, le=100)
    budget: int = Field(default=160, ge=8, le=1024)
    effective_from: dt.date | None = None
    effective_until: dt.date | None = None
    expires: dt.date | None = None
    enabled: bool = True
    approval: Literal["draft", "approved", "rejected"] = "draft"
    reviewer: str = ""
    verified: dt.date | None = None
    historical: bool = False
    revision: int = Field(default=0, ge=0)
    deleted: bool = False

    @model_validator(mode="after")
    def valid(self):
        https(self.url)
        check(
            not self.effective_from
            or not self.effective_until
            or self.effective_from <= self.effective_until,
            "Invalid date interval",
        )
        return self


def history(db, id):
    return [
        dict(json.loads(r[0]), changed=r[1], actor=r[2], operation=r[3])
        for r in db.execute(
            "select body,stamp,actor,action from revisions where id=? order by rev desc", (id,)
        )
    ]


def latest(db, id):
    row = db.execute(
        "select body from revisions where id=? order by rev desc limit 1", (id,)
    ).fetchone()
    return json.loads(row[0]) if row else None


def save(db, d, actor, action="edit"):
    id = d.id or "K" + secrets.token_hex(6)
    old = latest(db, id)
    check(
        (old or {}).get("revision", 0) == d.revision, "Newer revision exists. Reload before saving."
    )
    if old and action != "initial":
        check(old["historical"] == d.historical, "Preserve the historical classification")
        if id[0] != "K":
            check(
                all(
                    old[k] == getattr(d, k)
                    for k in ("authority", "url", "publisher", "employer", "jurisdiction")
                ),
                "Duplicate to change source identity",
            )
    row = d.model_dump(mode="json")
    row.update(id=id, revision=d.revision + 1)
    if action != "initial":
        row.update(
            reviewer=actor if d.approval == "approved" else "",
            verified=TODAY() if d.approval == "approved" else None,
        )
    blob = json.dumps(row, ensure_ascii=False)
    db.execute(
        "insert into revisions values(?,?,?,?,?,?,?)",
        (id, row["revision"], blob, sha(blob), now(), actor, action),
    )
    if not d.deleted:
        body = "\n".join(dict.fromkeys(filter(None, [d.summary, d.passages])))
        for n, start in enumerate(range(0, len(body), 840)):
            part = body[start : start + 900]
            key = sha(d.title + " " + d.semantic + " " + part)
            x = db.execute(
                "insert into chunks(id,rev,seq,hash,body) values(?,?,?,?,?)",
                (id, row["revision"], n, key, part),
            )
            db.execute(
                "insert into terms(rowid,words) values(?,?)",
                (x.lastrowid, d.title + " " + id + " " + d.keywords + " " + part),
            )
    audit(db, actor, action, id)
    return row


def records(db, as_of=""):
    """Inclusive effective dates. A later administrative withdrawal always wins."""
    result = {}
    for r in db.execute("select body from revisions order by id,rev desc"):
        x = json.loads(r[0])
        if x["id"] in result:
            continue
        if (
            as_of
            and x["enabled"]
            and not x["deleted"]
            and x["approval"] == "approved"
            and (x["effective_from"] or "") > as_of
        ):
            continue
        result[x["id"]] = x
    return result
