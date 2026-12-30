"""Start a separate application with a private scratch directory and exercise a real owner and viewer."""

import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from playwright.sync_api import sync_playwright


def verify(engine, entry):
    browser = engine.launch(headless=True)
    try:
        ctx = browser.new_context(
            viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True
        )
        page = ctx.new_page()
        page.set_default_timeout(15000)
        page.goto(entry)
        page.wait_for_selector("#links [data-copy]")
        invitation = page.locator("#links a").first.get_attribute("href")
        assert invitation.startswith("http://127.0.0.1:8789/app/#")
        assert "#" not in page.url
        viewer = browser.new_context(
            viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True
        )
        tab = viewer.new_page()
        tab.set_default_timeout(15000)
        errors = []
        tab.on("response", lambda r: errors.append(r.status) if r.status >= 400 else None)
        tab.goto(invitation)
        tab.wait_for_selector("#question")
        tab.fill("#question", "I need Friday off to care for my dad.")
        tab.click("#submit")
        tab.wait_for_selector("#draft")
        assert "Friday" in tab.input_value("#draft")
        assert not errors, errors
        assert tab.locator("#adminLaunch").count() == 0
        page.locator("summary", has_text="Expiration and access").first.click()
        page.once("dialog", lambda d: d.accept())
        page.locator("[data-grant=revoke]").first.click()
        page.locator("#links .tag", has_text="Inactive").first.wait_for()
        tab.reload()
        tab.get_by_text("Private session closed", exact=False).wait_for()
        viewer.close()
        ctx.close()
    finally:
        browser.close()


def main():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        dest = root / "owner.link"
        env = dict(
            os.environ,
            RETAIL_STATE=str(root / "state"),
            RETAIL_BASE="/app/",
            RETAIL_ORIGIN="http://127.0.0.1:8789",
            RI_MODEL_URL="",
            RI_EMBED_URL="",
        )
        p = subprocess.Popen(
            [
                sys.executable,
                "-B",
                "-m",
                "retail_insight",
                "standalone",
                "--port",
                "8789",
                "--link-file",
                str(dest),
            ],
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        try:
            for _ in range(100):
                if dest.exists() and dest.stat().st_size:
                    break
                if p.poll() is not None:
                    raise RuntimeError("Local launch failed")
                time.sleep(0.1)
            assert dest.stat().st_mode & 0o077 == 0
            entry = dest.read_text().strip()
            dest.unlink()
            with sync_playwright() as pw:
                verify(pw.chromium, entry)
        finally:
            p.terminate()
            out, err = p.communicate(timeout=10)
            assert b"/app/#" not in out + err
    print(
        "PASS standalone CLI, private owner file, separate viewer, draft and active-session revocation"
    )


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("FAIL standalone smoke test", type(exc).__name__)
        sys.exit(1)
