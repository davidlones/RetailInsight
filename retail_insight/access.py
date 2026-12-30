"""Access grants are exchanged from URL fragments. No secret is a path or query parameter."""

import os
import re
import secrets
import time
from typing import Literal

from pydantic import Field

from .api import ROLES, Caller, tool
from .storage import Input, audit, check, sha, uid

ORIGIN = os.environ.get("RETAIL_ORIGIN", "http://127.0.0.1:8787")
BASE = os.environ.get("RETAIL_BASE", "/app/")
check(
    re.fullmatch(r"/(?:[a-zA-Z0-9_.-]+/)+", BASE) and not {".", ".."} & set(BASE.split("/")),
    "Invalid base path",
)
check(
    re.fullmatch(r"https://[A-Za-z0-9.-]+(?::[0-9]+)?|http://127[.]0[.]0[.]1:[0-9]+", ORIGIN),
    "Use HTTPS or loopback",
)
TITLE = "Retail Insight — Associate Assistance Demonstration"
DAY = 86400


def issue(db, role="viewer", label=TITLE, days=7, id=None):
    check(role in ROLES[:-1], "Use a single-use owner ticket")
    id = id or uid()
    db.execute(
        "insert into links values(?,?,?,?,?,1,1)",
        (id, secrets.token_urlsafe(32), role, label, int(time.time()) + days * DAY),
    )
    return id


def bootstrap(db):
    if not db.execute("select 1 from links where id='demo'").fetchone():
        issue(db, id="demo")


def owner_ticket(db):
    t = secrets.token_urlsafe(32)
    db.execute("insert into tickets values(?,?,?)", (sha(t), time.time() + 45, "owner"))
    return dict(url=BASE + "#" + t)


def exchange(db, token):
    tick = int(time.time())
    check(isinstance(token, str) and 30 <= len(token) <= 80)
    db.execute("delete from sessions where expires<=?", (tick,))
    db.execute("delete from tickets where expires<=?", (tick,))
    ticket = db.execute(
        "delete from tickets where digest=? returning role", (sha(token),)
    ).fetchone()
    if ticket:
        link = "owner"
        rev = 0
        expires = tick + 1200
    else:
        row = db.execute(
            "select * from links where secret=? and enabled=1 and expires>?", (token, tick)
        ).fetchone()
        if not row:
            raise PermissionError()
        link = row["id"]
        rev = row["revision"]
        expires = min(tick + 8 * 3600, row["expires"])
    sid = uid()
    key = uid()
    csrf = uid()
    db.execute(
        "insert into sessions values(?,?,?,?,?,?)", (sid, sha(key), sha(csrf), link, rev, expires)
    )
    return dict(sid=sid, csrf=csrf, expires=expires), key


def authenticate(db, sid, key, csrf):
    row = db.execute(
        "select * from sessions where id=? and expires>?", (sid, time.time())
    ).fetchone()
    if (
        not row
        or not secrets.compare_digest(row["digest"], sha(key))
        or not secrets.compare_digest(row["csrf"], sha(csrf))
    ):
        raise PermissionError()
    if row["link"] == "owner":
        return Caller(db, "owner", "Site owner")
    grant = db.execute(
        "select * from links where id=? and revision=? and expires>? and enabled=1",
        (row["link"], row["revision"], time.time()),
    ).fetchone()
    if not grant:
        raise PermissionError()
    return Caller(
        db,
        grant["role"],
        grant["label"] + " / " + grant["id"][:6],
        sid if grant["role"] == "viewer" else grant["id"],
    )


class Link(Input):
    action: Literal["list", "extend", "expire", "rotate", "revoke", "issue"] = "list"
    id: str = "demo"
    days: int = Field(default=7, ge=1, le=90)
    role: Literal["viewer", "private", "contributor", "reviewer", "administrator"] = "viewer"
    label: str = Field(default="", max_length=90)
    revision: int = 0


@tool("owner")
def access_links(c, q: Link):
    db = c.db
    tick = int(time.time())
    key = q.id
    if q.action == "issue":
        check(len(q.label) >= 2, "Give this grant an attribution label.")
        key = issue(db, q.role, q.label, q.days)
    elif q.action != "list":
        old = db.execute("select * from links where id=?", (key,)).fetchone()
        check(old and q.revision == old["revision"], "Access changed. Reload this page.")
        if q.action == "extend":
            check(
                old["enabled"] and old["expires"] > tick, "Regenerate an expired or revoked link."
            )
            db.execute("update links set expires=expires+? where id=?", (DAY * q.days, key))
        else:
            enabled = int(q.action == "rotate")
            db.execute(
                "update links set expires=?,secret=?,enabled=?,revision=revision+1 where id=?",
                (tick + DAY * q.days if enabled else tick, secrets.token_urlsafe(32), enabled, key),
            )
            db.execute("delete from sessions where link=?", (key,))
    if q.action != "list":
        audit(db, c.actor, q.action, key)
    items = []
    for row in db.execute("select * from links order by rowid"):
        d = dict(row)
        secret = d.pop("secret")
        d["active"] = bool(d["enabled"] and d["expires"] > tick)
        if d["active"]:
            d["url"] = ORIGIN + BASE + "#" + secret
        items.append(d)
    return dict(items=items)
