import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from retail_insight import discovery as d
from sol_search.core import Engine


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        # Pin only the search clock so expiring citations stay reproducible.
        clock = patch("sol_search.core.now", return_value="2026-12-30T12:00:00+00:00")
        clock.start()
        self.addCleanup(clock.stop)
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        move = patch.object(d.s, "HOME", Path(temp.name))
        move.start()
        self.addCleanup(move.stop)
        off = patch.object(d, "backend", return_value=None)
        off.start()
        self.addCleanup(off.stop)

    def test_preview(self):
        with patch("sol_search.providers.fetch", return_value=[]) as send:
            r = d.run(d.Research(query="Leave for Quincy 99123 at basil@example.org"))
            self.assertEqual(r["preview"], "leave")
            self.assertFalse(send.called)
            with self.assertRaises(ValueError):
                d.run(
                    d.Research(
                        query="leave",
                        access="external",
                        public_terms="personalname 99123",
                        consent=True,
                    )
                )
            self.assertFalse(send.called)
            d.run(
                d.Research(
                    query="leave",
                    prior="site:example.org/private",
                    access="external",
                    public_terms="leave",
                    consent=True,
                )
            )
            self.assertEqual(send.call_args.args[1:3], ("leave", []))

    def test_three_views(self):
        r = d.run(d.Research(query="A supervisor refused assistance with intermittent leave"))
        self.assertTrue({"workers", "employer", "law"} <= {v["perspective"] for v in r["items"]})
        self.assertTrue(r["comparisons"])
        r = d.run(
            d.Research(
                query="site:reddit.com/r/walmart intermittent leave", perspectives=["workers"]
            )
        )
        self.assertEqual(r["items"][0]["coverage"], "snippet")
        self.assertIn("/r/walmart/", r["items"][0]["url"])

    def test_temporary(self):
        r = d.run(
            d.Research(
                query="marigold",
                import_text="description",
                import_title="marigold",
                import_url="https://example.org/topic",
            )
        )
        self.assertEqual(r["items"][0]["source"], "temporary import")
        with Engine(d.path(), readonly=True) as e:
            self.assertFalse(e.search("marigold", mode="keyword")["items"])

    def test_refuse_unsupported_access(self):
        for args in [
            dict(access="external"),
            dict(
                access="interactive", consent=True, public_terms="wages", public_site="example.org"
            ),
        ]:
            with self.assertRaises(ValueError):
                d.run(d.Research(query="wages", **args))

    def test_reviewed_discussion_request(self):
        args = dict(
            query="Case 12345 at basil@example.org about leave",
            prior="private draft",
            access="external",
            public_terms="leave",
            provider="pullpush",
            public_site="reddit.com/r/target",
            consent=True,
        )
        with patch("sol_search.providers.fetch", side_effect=TimeoutError()) as send:
            for override in [
                dict(consent=False),
                dict(public_site=""),
                dict(public_site="reddit.com"),
                dict(public_site="reddit.com/r/unauthorized"),
                dict(public_terms="leave 12345"),
                dict(perspectives=["law"]),
            ]:
                with self.assertRaises(ValueError):
                    d.run(d.Research(**(args | override)))
            self.assertFalse(send.called)
            r = d.run(d.Research(**args))
            self.assertTrue(r["items"])
            self.assertEqual(r["providers"][0]["status"], "Connection unavailable")
            self.assertEqual(
                send.call_args.args, ("pullpush", "leave", ["reddit.com/r/target"], "en", "")
            )
