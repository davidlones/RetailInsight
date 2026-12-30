"""Read-only operations for local connectors. No web search or index mutations."""

import json
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from .core import Engine
from .providers import PROVIDERS
from . import VERSION

FIELDS = {
    k: {"type": "string"}
    for k in ("query", "prior", "jurisdiction", "language", "since", "until", "as_of")
}
FIELDS.update(
    {
        k: {"type": "array", "items": {"type": "string"}}
        for k in ("domains", "perspectives", "kinds")
    }
)
FIELDS.update(
    mode={"type": "string", "enum": ["hybrid", "semantic", "keyword"]},
    feed={"type": "boolean"},
    days={"type": "integer", "minimum": 0, "maximum": 36500},
    limit={"type": "integer", "minimum": 1, "maximum": 50},
)


def openapi():
    spec = dict(
        openapi="3.1.0",
        info={"title": "SOL Semantic Search", "version": VERSION},
        paths={},
        components={"securitySchemes": {"local": {"type": "http", "scheme": "bearer"}}},
        security=[{"local": []}],
    )
    for op in ("search", "sources", "status"):
        fields = FIELDS if op == "search" else {}
        schema = dict(
            type="object",
            properties=fields,
            additionalProperties=False,
            required=["query"] if fields else [],
        )
        spec["paths"]["/v1/" + op] = {
            "post": dict(
                operationId="semantic" + op.title(),
                requestBody={"required": True, "content": {"application/json": {"schema": schema}}},
                responses={
                    "200": {
                        "description": "Read-only search or service metadata",
                        "content": {"application/json": {"schema": {"type": "object"}}},
                    },
                    "400": {"description": "Invalid request"},
                    "403": {"description": "Access denied"},
                },
            )
        }
    return spec


def invoke(path, operation, body, embedder=None):
    if (
        operation not in ("search", "sources", "status")
        or not isinstance(body, dict)
        or set(body) - (set(FIELDS) if operation == "search" else set())
    ):
        raise ValueError("Unsupported operation")
    for k, x in body.items():
        typ = FIELDS[k]["type"]
        if type(x) is not {"integer": int, "array": list, "string": str, "boolean": bool}[typ]:
            raise ValueError("Invalid type")
        if typ == "array" and (
            len(x) > 20 or not all(isinstance(v, str) and len(v) < 160 for v in x)
        ):
            raise ValueError("Invalid filter")
        if typ == "integer" and not FIELDS[k]["minimum"] <= x <= FIELDS[k]["maximum"]:
            raise ValueError("Invalid range")
    with Engine(path, embedder, readonly=True) as db:
        if operation == "search":
            return db.search(**body)
        if operation == "status":
            return dict(version=VERSION, **db.status())
        return dict(
            providers=PROVIDERS,
            subscriptions=[
                dict(status=c.get("status", "pending"), updated=c.get("checked", ""))
                for c in (json.loads(x[0]) for x in db.db.execute("select config from feeds"))
            ],
        )


def service(path, token, port=8789, embedder=None):
    if not token.isascii() or len(token) < 32:
        raise ValueError("Set a long random access secret")

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def reply(self, status, obj, mime="application/json"):
            data = obj if isinstance(obj, bytes) else json.dumps(obj).encode()
            self.send_response(status)
            for k, v in {
                "Content-Type": mime,
                "Content-Length": str(len(data)),
                "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; script-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
                "Cache-Control": "no-store",
                "Referrer-Policy": "no-referrer",
                "X-Content-Type-Options": "nosniff",
            }.items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(data)

        def valid(self):
            host = "127.0.0.1:" + str(self.server.server_port)
            return (
                self.headers.get("Host") == host
                and self.headers.get("Origin", "http://" + host) == "http://" + host
            )

        def do_GET(self):
            if not self.valid():
                return self.reply(403, {})
            if self.path == "/openapi.json":
                return self.reply(200, openapi())
            if self.path in ("/", "/ui.js"):
                page = self.path == "/"
                return self.reply(
                    200,
                    Path(__file__).with_name("index.html" if page else "ui.js").read_bytes(),
                    "text/html; charset=utf-8" if page else "text/javascript",
                )
            self.reply(404, {})

        def do_POST(self):
            if not self.valid() or not hmac.compare_digest(
                self.headers.get("Authorization", "").encode(), ("Bearer " + token).encode()
            ):
                return self.reply(403, {})
            try:
                n = int(self.headers.get("Content-Length", 0))
                if (
                    not self.path.startswith("/v1/")
                    or self.headers.get("Transfer-Encoding")
                    or self.headers.get_content_type() != "application/json"
                    or not 0 < n <= 8192
                ):
                    raise ValueError()
                value = invoke(path, self.path[4:], json.loads(self.rfile.read(n)), embedder)
            except Exception:
                return self.reply(400, {"error": "Invalid request or unavailable index"})
            self.reply(200, value)

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)
