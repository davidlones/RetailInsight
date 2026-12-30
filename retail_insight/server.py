import collections
import http.server
import json
import threading
import time
from http.cookies import SimpleCookie

from . import access, api, models
from . import storage as s

STATIC = s.ROOT / "static"
HOST = access.ORIGIN.split("//")[-1]
START = time.time()
budget = collections.deque()
guard = threading.Lock()
wake = threading.Event()


def reindex():
    while True:
        wake.wait(240)
        wake.clear()
        try:
            with s.database() as db:
                db.execute(
                    "delete from workspace where expires is not null and expires<=?", (time.time(),)
                )
                db.commit()
                models.index(db)
        except Exception:
            print("Local embedding unavailable. Retry scheduled.", flush=True)


def limit():
    with guard:
        while budget and budget[0] < time.monotonic() - 60:
            budget.popleft()
        if len(budget) >= 360:
            raise ValueError("Please wait a minute.")
        budget.append(time.monotonic())


class Handler(http.server.BaseHTTPRequestHandler):
    server_version = "RI"
    sys_version = ""

    def setup(self):
        super().setup()
        self.connection.settimeout(35)

    def log_message(self, *args):
        pass

    def reply(self, status, data, mime="application/json", cookie=""):
        if not isinstance(data, bytes):
            data = json.dumps(data, ensure_ascii=False, allow_nan=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "private, no-store, max-age=0")
        self.send_header("CDN-Cache-Control", "no-store")
        self.send_header("X-Robots-Tag", "noindex, nofollow, noarchive, noimageindex, nosnippet")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cross-Origin-Opener-Policy", "same-origin")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Permissions-Policy", "camera=(self),microphone=(),geolocation=()")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; script-src 'self'; connect-src 'self'; style-src 'self'; img-src 'self' data:; base-uri 'none'; form-action 'none'; frame-ancestors 'none'; manifest-src 'self' blob:",
        )
        if cookie:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def send_error(self, code, *args):
        self.reply(code, {"error": "Request unavailable"})

    def allowed(self):
        return (
            self.headers.get("Host") == HOST
            and (self.path.startswith(access.BASE) or self.path in self.server.owner_paths)
            and "?" not in self.path
        )

    def do_GET(self):
        if not self.allowed():
            return self.send_error(404)
        path = self.path[len(access.BASE) :]
        if path in ("", "boot.js"):
            name = path or "boot.html"
            return self.reply(
                200, (STATIC / name).read_bytes(), "text/javascript" if path else "text/html"
            )
        if path in (
            "app.js",
            "search.js",
            "journal.js",
            "theme.css",
            "manifest.webmanifest",
            "mark.svg",
        ):
            cookies = SimpleCookie(self.headers.get("Cookie", ""))
            with s.database() as db:
                for k, v in cookies.items():
                    if not k.startswith("ri_"):
                        continue
                    row = db.execute(
                        """select 1 from sessions s left join links l on s.link=l.id where s.id=? and s.digest=? and s.expires>?
                      and (s.link='owner' or (s.revision=l.revision and l.enabled=1 and l.expires>?))""",
                        (k[3:], s.sha(v.value), time.time(), time.time()),
                    ).fetchone()
                    if row:
                        return self.reply(
                            200,
                            (STATIC / path).read_bytes(),
                            {
                                "css": "text/css",
                                "svg": "image/svg+xml",
                                "webmanifest": "application/manifest+json",
                                "js": "text/javascript",
                            }[path.split(".")[-1]],
                        )
        self.send_error(403)

    do_HEAD = do_GET

    def do_POST(self):
        try:
            if (
                not self.allowed()
                or self.headers.get("Origin") != access.ORIGIN
                or self.headers.get("Sec-Fetch-Site", "same-origin") != "same-origin"
            ):
                raise PermissionError()
            if self.headers.get_content_type() != "application/json" or self.headers.get(
                "Transfer-Encoding"
            ):
                raise ValueError()
            length = int(self.headers.get("Content-Length", "-1"))
            if not 1 <= length <= 2100000:
                return self.send_error(413)
            limit()
            path = self.path[len(access.BASE) :]
            body = json.loads(self.rfile.read(length))
            s.check(isinstance(body, dict))
            cookie = ""
            with s.database() as db:
                if self.path in self.server.owner_paths:
                    if (
                        not self.server.authorize
                        or self.server.authorize(self.headers.get("Authorization", "")) is not True
                    ):
                        raise PermissionError()
                    result = access.owner_ticket(db)
                elif path == "session":
                    result, key = access.exchange(db, body.get("token"))
                    cookie = (
                        "ri_"
                        + result["sid"]
                        + "="
                        + key
                        + "; Path="
                        + access.BASE
                        + "; HttpOnly; SameSite=Strict; Max-Age="
                        + str(max(1, int(result["expires"] - time.time())))
                        + ("; Secure" if access.ORIGIN.startswith("https:") else "")
                    )
                else:
                    sid = self.headers.get("X-RI-Session", "")
                    token = SimpleCookie(self.headers.get("Cookie", "")).get("ri_" + sid)
                    c = access.authenticate(
                        db, sid, token.value if token else "", self.headers.get("X-RI-CSRF", "")
                    )
                    if path == "logout":
                        if c.role == "viewer":
                            db.execute("delete from workspace where owner=?", (s.sha(sid),))
                        db.execute("delete from sessions where id=?", (sid,))
                        result = {}
                        cookie = (
                            "ri_"
                            + sid
                            + "=; Path="
                            + access.BASE
                            + "; Max-Age=0; HttpOnly; SameSite=Strict"
                        )
                    elif path == "shell":
                        result = dict(markup=(STATIC / "app.html").read_text())
                    elif path.startswith("call/"):
                        op = path[5:]
                        result = api.invoke(c, op, body)
                        if op == "health":
                            result["uptime"] = int(time.time() - START)
                    else:
                        return self.send_error(404)
            if path in (
                "call/save_context",
                "call/review_proposal",
                "call/configure_models",
                "call/change_context",
            ):
                wake.set()
            self.reply(200, result, cookie=cookie)
        except PermissionError:
            self.reply(403, {"error": "Access denied or expired. Reopen a valid invitation."})
        except (ValueError, TypeError, KeyError, OverflowError) as e:
            safe = (
                str(e)
                if type(e) is ValueError
                and len(str(e)) < 115
                and not any(s in str(e) for s in ("\n", "\r", "://", "'", '"'))
                else ""
            )
            self.reply(
                400, {"error": safe or "Check the fields or document format. No changes saved."}
            )
        except Exception as e:
            print("Request failed", type(e).__name__, flush=True)
            self.reply(
                503,
                {
                    "error": "Service or document unavailable. Try again or use a plain-text excerpt."
                },
            )


class Server(http.server.ThreadingHTTPServer):
    owner_paths = frozenset()
    authorize = None

    def handle_error(self, *args):
        pass


def main(port, *, owner_paths=(), authorize=None, ready=None):
    with Server(("127.0.0.1", port), Handler) as http:
        # Extensions are trusted process configuration only. A request cannot install one.
        http.owner_paths = frozenset(owner_paths)
        http.authorize = authorize
        if ready:
            ready()
        threading.Thread(target=reindex, daemon=True).start()
        wake.set()
        try:
            http.serve_forever()
        except KeyboardInterrupt:
            pass
