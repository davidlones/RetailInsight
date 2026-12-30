"""Operator-provided exports only. Never open mailbox credentials or pickled indexes."""

import json
import datetime as dt
import email.policy
from email.parser import BytesParser
from .feeds import strip_markup, MAX
from .core import digest


def exports(kind, raw):
    if len(raw) > MAX:
        raise ValueError("Export too large")
    if kind == "alert":
        msg = BytesParser(policy=email.policy.default).parsebytes(raw)
        body = msg.get_body(preferencelist=("plain", "html"))
        if not body:
            raise ValueError("Select a message with a text body")
        text = body.get_content()
        if body.get_content_type() == "text/html":
            text = strip_markup(text)
        return [
            dict(
                title=str(msg.get("Subject") or "Saved search alert"),
                text=text,
                kind="user evidence",
                coverage="snippet",
                source="mail export",
            )
        ]
    out = []
    for line in raw.decode().splitlines():
        if not line.strip():
            continue
        if kind == "cdx":
            x = json.loads(line[line.index("{") :])
            stamp = x.get("timestamp") or line.split(" ")[1]
            out.append(
                dict(
                    url=x["url"],
                    title=x["url"][:400],
                    text=x.get("mime", ""),
                    source="Common Crawl index",
                    coverage="metadata",
                    revision=stamp,
                    retrieved=dt.datetime.strptime(stamp, "%Y%m%d%H%M%S").isoformat() + "Z",
                )
            )
        elif kind == "jetstream":
            x = json.loads(line)
            c = x.get("commit", {})
            if c.get("collection") != "app.bsky.feed.post":
                continue
            key = digest(x["did"] + "/" + c["rkey"])
            if c["operation"] == "delete":
                out.append(dict(id=key, delete=True))
                continue
            obj = c["record"]
            text = obj.get("text", "")
            if text:
                out.append(
                    dict(
                        id=key,
                        url="https://bsky.app/profile/" + x["did"] + "/post/" + c["rkey"],
                        title=text[:90],
                        text=text,
                        kind="community link",
                        source="Jetstream export",
                        coverage="snippet",
                        published=obj.get("createdAt"),
                        revision=c.get("rev"),
                    )
                )
        elif kind == "knowledge":
            x = json.loads(line)
            out.append(
                dict(
                    id=x.get("id", ""),
                    title=x["title"],
                    text=x.get("passage", x.get("text", "")),
                    url=x.get("url", ""),
                    source="authorized knowledge export",
                    coverage="snippet",
                    revision=x.get("version", ""),
                )
            )
        else:
            raise ValueError("Unknown import format")
    return out


def ingest(engine, kind, raw):
    docs = exports(kind, raw)
    if kind == "jetstream":
        latest = {r["id"]: r for r in docs}
        engine.remove([k for k, r in latest.items() if r.get("delete")])
        docs = [r for r in latest.values() if not r.get("delete")]
    return engine.index(docs)
