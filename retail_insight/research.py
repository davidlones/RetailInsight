"""Untrusted input is data. Network imports are limited to reviewed catalog destinations."""

import csv
import hashlib
import io
import ipaddress
import json
import re
import socket
import ssl
import subprocess
import urllib.parse
from pathlib import Path

from bs4 import BeautifulSoup
from defusedxml import ElementTree
from pydantic import Field

from .storage import Input, Record, audit, check, dataset, https, latest, now, save, sha, uid

LIMIT = 1536000


def validate_url(url):
    if not url:
        return "text only"
    host = urllib.parse.urlsplit(https(url)).hostname
    check(
        "." in host
        and re.fullmatch("[a-zA-Z0-9.-]+", host)
        and not host.lower().endswith(
            (".local", ".internal", ".localhost", ".lan", ".home", ".test", ".onion")
        ),
        "Public DNS name required",
    )
    check(not re.fullmatch(r"[0-9xXa-fA-F.]+", host), "Use a public hostname")
    return (
        "known catalog URL"
        if any(r["url"] == url for r in dataset("sources"))
        else "manual review required • URL has not been fetched"
    )


def fetch_source(id):
    import urllib3

    rec = next(
        (
            x
            for x in dataset("sources")
            if x["source_id"] == id and x["enabled"] and x["verification"] == "direct"
        ),
        None,
    )
    check(rec, "Only directly reviewed public registry entries can be refreshed.")
    u = urllib.parse.urlsplit(rec["url"])
    addresses = {v[4][0] for v in socket.getaddrinfo(u.hostname, 443, type=socket.SOCK_STREAM)}
    check(
        addresses and all(ipaddress.ip_address(ip).is_global for ip in addresses),
        "Non-public destination",
    )
    conn = urllib3.HTTPSConnectionPool(
        sorted(addresses)[0],
        443,
        server_hostname=u.hostname,
        assert_hostname=u.hostname,
        cert_reqs=ssl.CERT_REQUIRED,
        timeout=8,
    )
    try:
        r = conn.urlopen(
            "GET",
            u.path + ("?" + u.query if u.query else ""),
            headers={
                "Host": u.hostname,
                "User-Agent": "RetailInsight reference review/2.0",
                "Accept-Encoding": "identity",
            },
            retries=False,
            redirect=False,
            preload_content=False,
        )
        check(
            r.status == 200 and not r.headers.get("Content-Encoding"),
            "Source unavailable. No changes.",
        )
        raw = r.read(LIMIT + 1)
        check(len(raw) <= LIMIT, "Document too large")
        return dict(
            id=id,
            sha256=hashlib.sha256(raw).hexdigest(),
            same=hashlib.sha256(raw).hexdigest() == rec["origin_sha256"],
            checked=now(),
            preview=parse("page.pdf" if raw.startswith(b"%PDF") else "page.html", raw)[:2000],
        )
    finally:
        conn.close()


def isolated(cmd, raw):
    pre = [
        "/usr/bin/prlimit",
        "--cpu=8",
        "--as=536870912",
        "--nofile=64",
        "--",
        "/usr/bin/bwrap",
        "--unshare-all",
        "--die-with-parent",
        "--clearenv",
        "--setenv",
        "PATH",
        "/usr/bin",
        "--setenv",
        "OMP_THREAD_LIMIT",
        "1",
        "--ro-bind",
        "/usr",
        "/usr",
        "--symlink",
        "usr/lib",
        "/lib",
        "--symlink",
        "usr/lib64",
        "/lib64",
        "--proc",
        "/proc",
        "--dev",
        "/dev",
        "--tmpfs",
        "/tmp",
        "--chdir",
        "/tmp",
        "--",
    ]
    p = subprocess.run(
        pre + cmd, input=raw, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=12
    )
    check(p.returncode == 0, "Document could not be read safely")
    return p.stdout[:200000].decode("utf8", errors="replace")


def parse(name, raw):
    check(0 < len(raw) <= LIMIT, "Use a file under 1.5 MB.")
    ext = Path(name).suffix.lower()
    if ext == ".pdf":
        check(raw.startswith(b"%PDF-") and b"%%EOF" in raw[-4096:], "Invalid PDF")
        text = isolated(["pdftotext", "-f", "1", "-l", "30", "-", "-"], raw)
    elif ext in (".png", ".jpg", ".jpeg"):
        check(raw.startswith((b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff")), "Invalid image")
        text = isolated(["tesseract", "stdin", "stdout", "-l", "eng"], raw)
    else:
        text = raw.decode("utf-8-sig")
        check("\x00" not in text, "Binary data refused")
        if ext in (".htm", ".html"):
            soup = BeautifulSoup(text, "html.parser")
            for node in soup.select("script,style,noscript,iframe,object,svg"):
                node.decompose()
            text = soup.get_text(" ", strip=True)
        elif ext == ".xml":
            text = " ".join(ElementTree.fromstring(raw).itertext())
        elif ext == ".json":
            text = json.dumps(json.loads(text), ensure_ascii=False, allow_nan=False)
        elif ext == ".csv":
            text = "\n".join(" | ".join(row) for row in csv.reader(io.StringIO(text), strict=True))
        else:
            check(ext in (".txt", ".md", ".markdown"), "Unsupported extension")
    text = " ".join(text.split())
    check(
        2 <= len(text) <= 50000,
        "Use a readable excerpt up to 50,000 characters. For scanned pages, upload an image for OCR.",
    )
    return text


class Proposal(Input):
    kind: str = Field(max_length=90, default="Document")
    record: Record


def submit(db, actor, p):
    d = p.record
    validation = validate_url(d.url)
    check(not d.deleted, "Deletion requires an administrator")
    if d.id:
        check(latest(db, d.id) is not None, "Unknown source")
    else:
        d.authority = "contribution"
    d.reviewer = ""
    d.verified = None
    d.approval = "draft"
    body = d.model_dump_json()
    fp = sha(" ".join((d.url + " " + d.summary + " " + d.passages).lower().split()))
    check(
        not db.execute(
            "select 1 from proposals where fingerprint=? and status!='rejected'", (fp,)
        ).fetchone(),
        "Duplicate proposal",
    )
    ident = uid()
    db.execute(
        "insert into proposals values(?,?,?,?,?,?,?,?)",
        (ident, actor, p.kind, now(), body, fp, "pending", ""),
    )
    audit(db, actor, "submit", ident, validation)
    return dict(id=ident, status="pending", validation=validation)


def review(db, actor, id, action, comment):
    r = db.execute("select * from proposals where id=?", (id,)).fetchone()
    check(r and r["status"] in ["pending", "reviewed"], "Already decided or missing")
    check(
        action in ("reviewed", "approved", "rejected") and comment.strip(),
        "A decision and review comment are required.",
    )
    d = Record.model_validate_json(r["body"])
    result = {}
    if action == "approved":
        check(r["status"] == "reviewed", "Complete a review first.")
        d.approval = "approved"
        result = save(db, d, actor, "approve")
    db.execute("update proposals set status=?,comment=? where id=?", (action, comment, id))
    audit(db, actor, action, id, comment)
    return dict(status=action, record=result)
