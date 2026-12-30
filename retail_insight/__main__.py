import argparse
import json
import os
import sqlite3
import sys
import threading
import webbrowser
from pathlib import Path

from . import access, api, models, providers, server
from . import storage as s

os.umask(0o077)
parser = argparse.ArgumentParser(prog="python3 -m retail_insight")
parser.add_argument(
    "action", choices=["init", "serve", "call", "index", "backup", "standalone", "schema", "open"]
)
parser.add_argument("operation", nargs="?")
parser.add_argument("--port", type=int, default=8787)
parser.add_argument(
    "--link-file",
    type=Path,
    help="Write a one-use owner link to a new private file instead of launching the browser.",
)
arg = parser.parse_args()
if arg.link_file and arg.action not in ("open", "standalone"):
    parser.error("--link-file requires open or standalone")
if arg.action in ("serve", "standalone") and "RETAIL_ORIGIN" not in os.environ:
    access.ORIGIN = f"http://127.0.0.1:{arg.port}"
    server.HOST = f"127.0.0.1:{arg.port}"

s.init()
with s.database() as db:
    providers.defaults(db)
    if arg.action in ("init", "standalone"):
        access.bootstrap(db)
    if arg.action == "index":
        print("New vectors", models.index(db))
    if arg.action == "backup":
        target = s.HOME / ("backup-" + s.now().replace(":", "-") + ".db")
        with sqlite3.connect(target) as out:
            db.backup(out)
            s.check(out.execute("pragma integrity_check").fetchone()[0] == "ok")
        print(target)
    if arg.action in ("call", "schema"):
        name = arg.operation or "openapi"
        s.check(name != "access_links", "Use the authenticated owner interface for invitations.")
        result = api.invoke(
            api.Caller(db, "owner", "Local operator"),
            name,
            json.load(sys.stdin) if arg.operation else {},
        )
        print(json.dumps(result, indent=2))


def open_owner():
    # A standalone listener is already bound before any ticket is generated.
    with s.database() as db:
        url = access.ORIGIN + access.owner_ticket(db)["url"]
    if arg.link_file:
        with arg.link_file.open("x") as stream:
            stream.write(url + "\n")
        print("One-use owner link saved for 45 seconds.", flush=True)
    else:
        threading.Timer(0.4, webbrowser.open, args=(url,)).start()


if arg.action == "open":
    open_owner()
elif arg.action in ("serve", "standalone"):
    server.main(arg.port, ready=open_owner if arg.action == "standalone" else None)
