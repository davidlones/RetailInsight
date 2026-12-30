# Install, operate and recover

## Reference installation

These steps target Ubuntu 22.04 on x86-64 with Python 3.10. System package installation is optional if the tools are already present. Work as a regular user. Run the application from the checked-out release directory.

```bash
sudo apt-get install python3.10 python3.10-venv git
umask 077
python3.10 -m venv .venv
. .venv/bin/activate
python -m pip install --require-hashes --only-binary=:all: -r requirements.lock
python -m pip check
python -c "import sqlite3 as s; assert s.sqlite_version_info >= (3,35); s.connect(':memory:').execute('create virtual table t using fts5(body)')"
export RETAIL_STATE="$HOME/.local/state/retail-insight"
python -m retail_insight standalone
```

The application creates a private state directory, seeds a SQLite database, binds to `127.0.0.1:8787` and opens an owner session. The first start creates a seven-day viewer invitation. Choose **Launch** in the owner view. The owner has access to contributor and administrative tools through the navigation menu. The login ticket expires after 45 seconds or one exchange. The resulting owner session lasts 20 minutes. To reopen it, use a second terminal with the same environment and run `python -m retail_insight open`.

On a machine without a browser, create a new private link file outside the repository. Use a trusted display and delete the file after use. Anyone who obtains the unused ticket gets owner access. A separate viewer invitation belongs in the associate tab. If the tab shows “Private session closed”, reopen the complete invitation or paste it into the recovery field. The shortened address omits the fragment. An expired or revoked invitation must be handled by the owner.

```bash
umask 077
mkdir -p "$HOME/.local/state/retail-insight"
python -m retail_insight standalone --link-file "$HOME/.local/state/retail-insight/owner.link"
```

The file must not already exist. Open its URL in a browser on the same machine or through a private loopback tunnel. The bare app path without a ticket or valid session deliberately shows a closed session. If you change the port, set the same `RETAIL_ORIGIN` in any terminal used to generate links.

## Operator CLI

The CLI runs with the local database owner's permissions. Keep it away from untrusted shells and use fictional data. These commands work without a browser.

```bash
python -m retail_insight init
printf '%s\n' '{"question":"How do I request one day off to care for my dad?"}' | python -m retail_insight call ask
printf '%s\n' '{"query":"banana"}' | python -m retail_insight call lookup_plu
python -m retail_insight schema
```

`init` is idempotent for existing source IDs and the main demo grant. To keep a persistent process without automatically opening a browser, run `python -m retail_insight serve` after initialization. Use `open` from a trusted terminal to manage invitations. An expired or revoked grant remains inactive until deliberately regenerated.

## Optional facilities

- Text, Markdown, CSV, HTML, XML and JSON imports use the Python dependencies. Linux PDF and image extraction additionally use `sudo apt-get install bubblewrap util-linux poppler-utils tesseract-ocr tesseract-ocr-eng`. The tests exercise a synthetic PDF. If the host prohibits the extraction sandbox, keep isolation enabled and use a text excerpt.
- Keyword and workflow search work without a model. To use local embeddings, supply an operator-managed Ollama service containing `nomic-embed-text:latest`, export `RI_EMBED_URL=http://127.0.0.1:11434` and run `python -m retail_insight index`. Reuse the environment when starting the app. You can choose an available embedding model in owner settings.
- For optional evidence selection, set `RI_MODEL_URL` to a trusted loopback HTTP origin supporting `/v1/models` and `/v1/chat/completions`. Select an available model under **Settings → System health** and enable local selection in preferences. The server sends the assembled evidence to that model. Review its logging and retention first. No models are bundled.
- The enterprise adapter is synthetic. Direct Reddit access is off by default. See [Research](RESEARCH.md) for separate user-initiated search options. See [privacy boundaries](PRIVACY.md) before enabling integrations.

## Controlled hosting

The included Python HTTP server is intended for loopback use. For a separate private deployment, assign a dedicated hostname and TLS reverse proxy, a restricted service account and an owner-only persistent state directory. Set `RETAIL_ORIGIN` to the exact HTTPS origin without a path or trailing slash. `RETAIL_BASE` defaults to `/app/`. Use the same origin, base and state for all commands. The base must start and end with a slash.

Forward exactly that prefix to the loopback process. Preserve Host, Origin, cookies and the full path. Disable caching, request and response body logging, link previews, analytics and indexing. Enforce request size, connection, rate and timeout limits. Do not expose the loopback listener or database. Keep other applications off this origin because browser storage is shared by origin. Generate owner tickets only from a trusted terminal. Test anonymous denial and active-session revocation before sharing access. No hosted service configuration ships here.

## Backup, upgrade and rollback

1. Make a separate encrypted journal backup in the same browser. Verify that the passphrase works. The server cannot recover this journal.
2. Run `python -m retail_insight backup` with the correct state. This creates an integrity-checked **plaintext** SQLite copy in that directory. It can contain active credentials and workspace data. Encrypt the copy using your organization's approved backup system and restrict its readers.
3. Before changing versions, record the tag and copy the current configuration outside the repository. Test new code with a separate state directory. To stage a restore, stop the test process, create a fresh private directory and copy the verified backup there as `store.db`. Do not mix WAL files or replace a running database.
4. Before ever serving a restored database, clear old sessions and tickets, disable invitations, and check integrity. Use the following in the **isolated restore directory** only. Then start the selected release using the new state directory. Check the owner UI and regenerate only invitations you intend to restore.

```bash
python - <<'PY'
import sqlite3
with sqlite3.connect("file:store.db?mode=rw", uri=True) as db:
    assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    assert not db.execute("PRAGMA foreign_key_check").fetchall()
    db.execute("DELETE FROM sessions")
    db.execute("DELETE FROM tickets")
    db.execute("UPDATE links SET enabled=0, revision=revision+1")
PY
```

For code rollback, stop only this instance, switch back to the known working release and use its compatible database. Retain the newer copy separately. This release uses schema version 1.

## Tests

In a fresh virtual environment, install the complete development lock and matching browser engines. On a minimal Linux machine Playwright may need system browser dependencies. Its `--with-deps` option needs package management privileges. If the dependencies are already present, use `python -m playwright install --only-shell chromium webkit`.

```bash
python -m pip install --require-hashes --only-binary=:all: -r requirements-dev.lock
python -m playwright install --with-deps --only-shell chromium webkit
python -m unittest discover -v
python -m tests.standalone
python -m tests.browser
export RETAIL_STATE="$(mktemp -d)"
python -m retail_insight init
python -m tests.benchmark
python -m tests.holdout
python -m tests.evaluate_search
```

The browser suites bind local ports 8788 and 8789 and use disposable data. Reports go into ignored `evidence/`. Run with local model and live community variables unset for a baseline. The dependency locks cover the reference interpreter. The runtime lock comes from `requirements.txt` and the test lock includes the additions in `requirements-dev.in`. Keep both hash-pinned and review changes before an upgrade.
