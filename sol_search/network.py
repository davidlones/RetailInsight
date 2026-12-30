"""HTTPS retrieval for approved endpoints. No redirects, proxy inheritance or authentication."""

import ipaddress
import json
import re
import socket
import ssl
import time
import threading
import urllib3
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit
from .core import clean_url
from .query import matches

UA = "SOLSemanticSearch/1.1 (https://github.com/davidlones/SOL-SemanticSearch)"
MAX = 1800000


class Unavailable(Exception):
    pass


_lock = threading.Lock()
_next = {}


def request(url, conditional=None):
    u = urlsplit(clean_url(url))
    if (
        not re.fullmatch(r"[a-z0-9.-]+", u.hostname)
        or "." not in u.hostname
        or u.hostname.endswith(
            (".local", ".home", ".internal", ".localhost", ".test", ".onion", ".")
        )
    ):
        raise ValueError("Public host required")
    if any(matches(url, d) for d in ("reddit.com", "redd.it", "redditmedia.com")):
        raise ValueError("Use an authorized provider or manual import")
    pullpush = u.hostname == "api.pullpush.io"
    with _lock:
        if _next.get(u.hostname, 0) > time.monotonic():
            raise Unavailable("Cooling down")
    addresses = {v[4][0] for v in socket.getaddrinfo(u.hostname, 443, type=socket.SOCK_STREAM)}
    if not addresses or any(
        not ipaddress.ip_address(a).is_global or ipaddress.ip_address(a).is_multicast
        for a in addresses
    ):
        raise ValueError("Non-public address")
    with _lock:
        if _next.get(u.hostname, 0) > time.monotonic():
            raise Unavailable("Cooling down")
        _next[u.hostname] = time.monotonic() + (10 if pullpush else 1.2)
    headers = {"User-Agent": UA, "Host": u.hostname, "Accept-Encoding": "identity"}
    for k, v in (conditional or {}).items():
        if k in ("If-None-Match", "If-Modified-Since") and v:
            headers[k] = v
    conn = urllib3.HTTPSConnectionPool(
        sorted(addresses)[0],
        443,
        server_hostname=u.hostname,
        assert_hostname=u.hostname,
        cert_reqs=ssl.CERT_REQUIRED,
        timeout=urllib3.Timeout(
            connect=3, read=45 if pullpush and u.path == "/reddit/search/submission/" else 6
        ),
    )
    try:
        r = conn.urlopen(
            "GET",
            u.path + ("?" + u.query if u.query else ""),
            headers=headers,
            redirect=False,
            retries=False,
            preload_content=False,
        )
        if r.status == 304:
            return 304, dict(r.headers), b""
        if r.status in (429, 503):
            delay = r.headers.get("Retry-After", "")
            try:
                seconds = (
                    int(delay)
                    if delay.isdigit()
                    else parsedate_to_datetime(delay).timestamp() - time.time()
                )
                deadline = time.monotonic() + max(0, seconds)
            except (ValueError, TypeError, OverflowError, OSError):
                deadline = time.monotonic() + 3600
            with _lock:
                _next[u.hostname] = max(_next[u.hostname], deadline)
        if r.status != 200:
            raise Unavailable("HTTP " + str(r.status))
        if r.headers.get("Content-Encoding", "identity") != "identity":
            raise Unavailable("Unsupported compression")
        data = r.read(MAX + 1)
        if len(data) > MAX:
            raise ValueError("Source too large")
        return r.status, {k.lower(): v for k, v in r.headers.items()}, data
    except urllib3.exceptions.TimeoutError as exc:
        raise Unavailable("Provider timed out") from exc
    finally:
        conn.close()


def loopback(endpoint, path, data=None, timeout=4):
    u = urlsplit(endpoint)
    if (
        u.scheme != "http"
        or u.hostname not in ("127.0.0.1", "::1")
        or u.username
        or u.password
        or u.path not in ("", "")
        or u.fragment
        or u.query
    ):
        raise ValueError("Loopback endpoint required")
    p = urllib3.HTTPConnectionPool(u.hostname, u.port or 80, timeout=timeout)
    try:
        r = p.urlopen(
            "POST" if data else "GET",
            path,
            body=json.dumps(data).encode() if data else None,
            headers={"Content-Type": "application/json"},
            redirect=False,
            retries=False,
            preload_content=False,
        )
        if r.status != 200:
            raise Unavailable("Local provider unavailable")
        return json.loads(r.read(MAX))
    finally:
        p.close()


class Ollama:
    def __init__(
        self, endpoint="http://127.0.0.1:11434", model="nomic-embed-text:latest", threads=2
    ):
        self.endpoint = endpoint
        self.model = model
        self.threads = min(8, max(1, threads))

    @property
    def version(self):
        models = loopback(self.endpoint, "/api/tags")["models"]
        return self.model + "@" + next(m["digest"] for m in models if m["name"] == self.model)

    def __call__(self, texts, query):
        prefix = "search_query: " if query else "search_document: "
        return loopback(
            self.endpoint,
            "/api/embed",
            dict(
                model=self.model,
                input=[prefix + s[:1700] for s in texts],
                options={"num_gpu": 0, "num_thread": self.threads},
            ),
            5 if query else 35,
        )["embeddings"]


def local_expander(endpoint, model):
    def generate(query):
        return loopback(
            endpoint,
            "/api/generate",
            dict(
                model=model,
                prompt="Return only eight relevant search synonyms for this topic. " + query,
                stream=False,
                options={"num_predict": 40, "num_gpu": 0, "temperature": 0},
            ),
        )["response"]

    return generate


def cross_encoder(path):
    from sentence_transformers import CrossEncoder

    encoder = CrossEncoder(path, device="cpu", local_files_only=True, trust_remote_code=False)
    return lambda q, docs: encoder.predict([(q, s) for s in docs], batch_size=4)
