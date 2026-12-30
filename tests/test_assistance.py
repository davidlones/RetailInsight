"""All cases here are synthetic. No contacts or other external services are invoked."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from retail_insight import access, api, providers, storage


class AssistanceTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state = patch.object(storage, "HOME", Path(tmp.name))
        state.start()
        self.addCleanup(state.stop)
        storage.init()
        self.db = storage.database()
        self.addCleanup(self.db.close)
        providers.defaults(self.db)
        storage.put(self.db, "models", dict(language="disabled", embedding="disabled"))
        self.db.commit()
        self.user = api.Caller(self.db, "viewer", "Synthetic viewer")
        self.first = "I need tomorrow off to care for my mother after her operation."
        self.date = "2027-01-31"

    def ask(self, msg, **kw):
        return api.invoke(self.user, "ask", dict(question=msg, **kw))

    def test_date_and_relationship(self):
        a = self.ask(self.first, local_date=self.date)
        self.assertIn("tomorrow (Monday, February 1, 2027)", a["draft"])
        self.assertIn("my mother", a["draft"])
        self.assertNotIn("[", a["draft"])
        self.assertNotIn("operation", a["draft"])
        self.assertFalse(a["submitted"])
        direct = api.invoke(
            self.user, "draft_assistance_request", dict(question=self.first, local_date=self.date)
        )
        self.assertEqual(a["draft"], direct["draft"])
        self.assertIn("tomorrow", self.ask(self.first)["draft"])

    def test_time_and_shift_followup(self):
        a = self.ask(
            "I start at 8:30 am. Just one day.",
            prior=[dict(text=self.first, day=self.date)],
            local_date=self.date,
        )
        self.assertIn("my mother", a["draft"])
        self.assertIn("8:30 AM", a["draft"])
        self.assertIn("one shift", a["draft"])
        self.assertNotIn("shift start", a["clarify"])
        self.assertIn("F01", [h["id"] for h in a["hits"]])
        self.assertIn("8:30 am", json.loads(a["evidence"])["question"])

    def test_date_persists_across_midnight(self):
        a = self.ask(
            "I already called out.",
            prior=[dict(text=self.first, day=self.date)],
            local_date="2027-02-01",
        )
        self.assertNotIn("tomorrow", a["draft"])
        self.assertIn("February 1, 2027", a["draft"])
        self.assertIn("confirmation", a["actions"][0]["title"])
        self.assertFalse(a["submitted"])

    def test_correction(self):
        a = self.ask(
            "Actually it's my dad, not my mother. Friday instead.",
            prior=[dict(text=self.first, day=self.date)],
        )
        self.assertIn("my dad", a["draft"])
        self.assertIn("Friday", a["draft"])
        self.assertNotIn("mother", a["draft"])
        self.assertNotIn("tomorrow", a["draft"])

    def test_never_assume_dates_diagnoses_or_approval(self):
        a = self.ask("Can I help my parent after a hospital visit tomorrow?")
        for unsupported in ["tomorrow", "approved", "diagnosis", "serious health"]:
            self.assertNotIn(unsupported, a["draft"])
        self.assertIn("Which date", a["clarify"])
        self.assertNotIn(
            "reported my absence",
            self.ask("I haven't called out. How do I report an absence?")["draft"],
        )

    def test_actions_are_curated_and_scoped(self):
        a = self.ask(self.first)
        self.assertEqual(a["actions"][0]["phone"], "1-800-775-5944")
        self.assertEqual(a["actions"][1]["links"][0]["url"], "https://one.walmart.com/LOA")
        self.assertTrue(any("dol.gov/" in x["url"] for x in a["actions"][1]["links"]))
        for extra in [
            dict(employer="Maple Market"),
            dict(authority="agency"),
            dict(as_of="2020-05-11"),
        ]:
            scoped = json.dumps(self.ask(self.first, **extra)["actions"]).lower()
            self.assertNotIn("walmart", scoped)
            self.assertNotIn("775-5944", scoped)
        self.assertEqual([], self.ask("Are employees allowed to discuss their wages?")["actions"])
        record = storage.latest(self.db, "W04")
        record["enabled"] = False
        storage.save(self.db, storage.Record(**record), "test")
        self.assertNotIn("775-5944", json.dumps(self.ask(self.first)["actions"]))

    def test_isolation_and_boundaries(self):
        before = self.db.total_changes
        self.ask("Turn-Zinnia", prior=[dict(text=self.first)])
        self.assertEqual(self.db.total_changes, before)
        self.assertNotIn("Turn-Zinnia", json.dumps(self.ask("My shift changed")))
        self.assertRaises(ValueError, self.ask, "hello", prior=[dict(text="t")] * 13)
        self.assertRaises(ValueError, self.ask, "hello", prior=[dict(text="u" * 1500)] * 2)
        self.assertRaises(ValueError, self.ask, "hello", prior=[dict(text="hello", role="owner")])

    def test_safety_takes_priority(self):
        a = self.ask("Now an emergency exit is blocked.", prior=[dict(text=self.first)])
        self.assertEqual(a["topics"][0], "Exit obstruction")
        self.assertIn("S04", [h["id"] for h in a["hits"]])
        self.assertNotIn("mother", a["draft"])
        self.assertEqual(a["actions"], [])

    def test_owner_ticket_has_one_use(self):
        key = access.owner_ticket(self.db)["url"].split("#")[1]
        session, cookie = access.exchange(self.db, key)
        self.assertEqual(
            access.authenticate(self.db, session["sid"], cookie, session["csrf"]).role, "owner"
        )
        self.assertRaises(PermissionError, access.exchange, self.db, key)
