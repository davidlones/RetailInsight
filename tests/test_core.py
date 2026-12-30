import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from retail_insight import access, api, inventory, providers, research
from retail_insight import storage as s


class Suite(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        old = s.HOME
        s.HOME = Path(self.tmp.name)
        self.addCleanup(setattr, s, "HOME", old)
        s.init()
        self.db = s.database()
        self.addCleanup(self.db.close)
        providers.defaults(self.db)
        s.put(self.db, "models", dict(language="disabled", embedding="disabled"))
        self.db.commit()

    def call(self, fn, role="viewer", **kw):
        with self.db:
            return api.invoke(api.Caller(self.db, role, role), fn, kw)

    def test_workplace(self):
        for q, src in [
            ("My dad is in hospital. How do I take tomorrow off to help him?", "F01"),
            ("Please explain this to me in writing because of a medical condition", "F07"),
            ("My manager told me to use a broken baler", "S02"),
            ("Freight is blocking the emergency exit again", "S04"),
            ("I reported a safety issue last week and now my schedule has changed", "S07"),
            ("Can my coworkers and I discuss wages?", "F11"),
            ("Will using PPTO remove my attendance point?", "W10"),
        ]:
            d = self.call("ask", question=q)
            self.assertIn(src, [h["id"] for h in d["hits"]])
            self.assertTrue(d["draft"] and d["clarify"])
            if src == "S07":
                self.assertIn("alone", d["step"])
            if src == "W10":
                self.assertIn("can’t confirm", d["step"])

    def test_rate_limit(self):
        p = providers.all_providers(self.db)[0]
        p["rate"] = 1
        providers.store(self.db, p)
        self.call("get_schedule")
        self.assertRaisesRegex(ValueError, "rate limit", self.call, "get_schedule")

    def test_scope(self):
        self.assertFalse(
            self.call("search_employer_guidance", question="attendance", employer="Maple Market")[
                "hits"
            ]
        )
        self.assertNotIn("T07", [x["id"] for x in self.call("ask", question="paycheck")["hits"]])
        x = self.call("search_regulations", question="baler")
        self.assertTrue(x["hits"] and all(r["authority"] == "regulation" for r in x["hits"]))
        self.assertTrue(self.call("lookup_contact", query="attendance")["items"])
        self.assertFalse(self.call("lookup_contact", query="attendance", employer="Other")["items"])

    def test_products(self):
        self.assertGreaterEqual(len(inventory.ITEMS), 100)
        p = providers.all_providers(self.db)[0]
        p["rate"] = 300
        providers.store(self.db, p)
        for x in inventory.ITEMS:
            for attr in ["upc", "sku"]:
                self.assertEqual(self.call("lookup_" + attr, query=x[attr])["items"], [x])
        self.assertEqual(
            self.call("lookup_plu", query="What is the code for bananas?")["items"][0]["value"],
            "4011",
        )
        self.assertEqual(
            self.call(
                "search_inventory",
                query="Where is the little thing that keeps a fitted sheet from coming off the mattress?",
            )["items"][0]["sku"],
            "RI-00100",
        )
        self.assertEqual(
            self.call(
                "search_product",
                query="I need an adapter that lets me connect my old television to a newer computer.",
            )["items"][0]["sku"],
            "RI-00200",
        )
        self.assertTrue(self.call("search_recalls", query="hair dryer")["rows"])
        self.assertIn("safety", self.call("search_recalls", query="no-such-item-997")["warning"])

    def test_context_dates_and_all_chunks(self):
        x = self.call(
            "save_context",
            "administrator",
            title="Violet demo policy",
            summary="Violet doors open",
            passages="blue " * 950 + "rare ending",
            effective_from="2024-01-01",
            effective_until="2024-12-31",
            approval="approved",
        )["record"]
        self.assertGreater(len(self.call("retrieve_document", id=x["id"])["chunks"]), 5)
        self.call(
            "save_context",
            "administrator",
            **dict(
                x,
                summary="Violet doors close",
                version="2",
                effective_from="2025-01-01",
                effective_until=None,
            ),
        )["record"]
        for day, version in [("2024-06-01", "1"), ("2025-07-01", "2")]:
            d = self.call("search_knowledge", question="violet", as_of=day)
            self.assertEqual(d["hits"][0]["version"], version)
        self.assertRaises(ValueError, self.call, "save_context", "administrator", **x)
        self.call("change_context", "administrator", id=x["id"], current=2, action="delete")
        self.assertFalse(
            self.call("search_knowledge", question="violet", as_of="2024-06-01")["hits"]
        )
        self.call(
            "change_context", "administrator", id=x["id"], current=3, revision=1, action="restore"
        )
        self.assertEqual(len(self.call("compare_policy_versions", id=x["id"])["items"]), 3)
        self.assertEqual(
            len(self.call("compare_policy_versions", "administrator", id=x["id"])["items"]), 4
        )

    def test_workspace_isolation(self):
        d = {"title": "Local example", "summary": "lemony test"}
        one = api.Caller(self.db, "viewer", "demo", "first")
        two = api.Caller(self.db, "viewer", "demo", "second")
        api.invoke(one, "private_workspace", {"action": "save", "record": d})
        self.assertEqual(
            len(api.invoke(one, "search_workspace", {"question": "lemony"})["items"]), 1
        )
        self.assertEqual(api.invoke(two, "private_workspace", {})["items"], [])
        self.assertFalse(self.call("search_knowledge", question="lemony")["hits"])

    def test_review(self):
        record = {
            "title": "Synthetic green location",
            "summary": "spruce tree",
            "keywords": "spruce",
        }
        self.assertRaises(PermissionError, self.call, "submit_source_proposal", record=record)
        a = self.call("submit_source_proposal", "contributor", record=record)
        self.assertFalse(self.call("search_knowledge", question="spruce")["hits"])
        self.assertRaises(
            ValueError, self.call, "submit_source_proposal", "contributor", record=record
        )
        args = dict(id=a["id"], comment="test")
        self.assertRaises(
            ValueError, self.call, "review_proposal", "administrator", action="approved", **args
        )
        self.call("review_proposal", "reviewer", action="reviewed", **args)
        self.assertRaises(
            PermissionError, self.call, "review_proposal", "reviewer", action="approved", **args
        )
        self.call("review_proposal", "administrator", action="approved", **args)
        self.assertTrue(self.call("search_knowledge", question="spruce")["hits"])
        self.assertRaises(PermissionError, self.call, "access_links", "administrator")
        self.assertRaises(PermissionError, self.call, "providers", "reviewer")

    def test_security(self):
        for url in (
            "file:///etc/passwd",
            "http://example.com",
            "https://127.0.0.1/",
            "https://10.0.0.1/",
            "https://[::1]/",
            "https://me:secret@localhost/",
        ):
            self.assertRaises(ValueError, research.validate_url, url)
        self.assertRaises(ValueError, self.call, "create_private_incident", caseName="not allowed")
        self.assertRaises(ValueError, self.call, "search_reddit", query="test", live=True)
        self.assertEqual(self.call("search_reddit", query="wages", end="2020-01-01")["items"], [])

    def test_documents(self):
        for kind, data in {
            "md": "# alpha",
            "txt": "alpha",
            "html": "<script>alert(2)</script><p>alpha</p>",
            "csv": "alpha,beta",
            "json": '{"test":"alpha"}',
            "xml": "<p>alpha</p>",
        }.items():
            value = research.parse("item." + kind, data.encode())
            self.assertIn("alpha", value)
            self.assertNotIn("alert", value)
        for name, b in [
            ("doc.pdf", b"abc"),
            ("doc.xml", b'<!DOCTYPE doc [<!ENTITY x "abc">]><a>&x;</a>'),
            ("d.json", b"{"),
            ("bad.py", b"pass"),
            ("a.md", b"x" * 1600000),
        ]:
            with self.assertRaises(Exception):
                research.parse(name, b)
        from reportlab.pdfgen.canvas import Canvas

        file = io.BytesIO()
        can = Canvas(file)
        can.drawString(50, 800, "Synthetic PDF")
        can.save()
        self.assertIn("Synthetic PDF", research.parse("doc.pdf", file.getvalue()))

    def test_offline(self):
        self.assertIn("CONFIGURATION", self.call("get_leave_status", employer="off")["status"])
        self.assertRaises(
            ValueError,
            self.call,
            "save_provider",
            "administrator",
            name="Offline",
            type="Leave administration",
            employer="off",
            adapter="pending",
            enabled=True,
        )
        s.put(self.db, "models", dict(language="unreachable", embedding="missing"))
        with patch("retail_insight.models.call", side_effect=OSError):
            x = self.call("ask", question="baler sensor", model=True)
            self.assertFalse(x["semantic"])
            self.assertIn("unavailable", x["inference"]["status"])
        d = self.call(
            "save_context",
            "administrator",
            title="stale reference",
            summary="test article",
            expires="2020-01-01",
            approval="approved",
        )["record"]
        self.assertEqual(
            self.call("search_knowledge", question="stale")["excluded"][d["id"]], "expired"
        )

    def test_grants(self):
        access.bootstrap(self.db)
        item = self.call("access_links", "owner")["items"][0]
        sid, key = access.exchange(self.db, item["url"].split("#")[1])
        args = (self.db, sid["sid"], key, sid["csrf"])
        self.assertEqual(access.authenticate(*args).role, "viewer")
        self.assertRaises(PermissionError, access.authenticate, *args[:3], "bad")
        self.call("access_links", "owner", action="rotate", revision=1)
        self.assertRaises(PermissionError, access.authenticate, *args)
        self.assertRaises(PermissionError, access.exchange, self.db, item["url"].split("#")[1])
        self.call("access_links", "owner", action="expire", revision=2)
        self.assertFalse(self.call("access_links", "owner")["items"][0]["active"])

    def test_model_grounding(self):
        s.put(self.db, "models", dict(language="test", embedding="disabled"))

        def answer(id):
            return {
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {"id": id, "answer": "fabricated", "question": "When is the shift?"}
                            )
                        }
                    }
                ]
            }

        with patch("retail_insight.models.call", return_value=answer("S02")):
            x = self.call("ask", question="a baler is broken", model=True)
            self.assertEqual(
                x["inference"]["answer"], next(r["text"] for r in x["hits"] if r["id"] == "S02")
            )
        with patch("retail_insight.models.call", return_value=answer("F99")):
            self.assertIn(
                "unavailable",
                self.call("ask", question="a baler is broken", model=True)["inference"]["status"],
            )

    def test_registry(self):
        self.assertGreaterEqual(len(s.dataset("sources")), 51)
        self.assertGreaterEqual(len(self.call("contexts")["items"]), 15)
        self.assertGreaterEqual(len(self.call("openapi")["paths"]), 31)
        self.assertNotIn("W06", [x["id"] for x in self.call("contexts")["items"]])


if __name__ == "__main__":
    unittest.main()
