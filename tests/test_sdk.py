import asyncio
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

from reflex_decisions import Audit, Reflex, StaleHandle

X, Y = {"team": "red"}, {"team": "blue"}


def register(lab, revision="a"):
    return lab.register("desk", {"team": ["red", "blue"]}, ["one", "two"], revision=revision)


class SDK(unittest.TestCase):
    def test_shadow_and_schema(self):
        with Reflex(audit=Audit(rate=1)) as lab:
            d = register(lab)
            self.assertFalse(d.decide(X, lambda: "one").automatic)
            self.assertIsNone(d.explain(X).label)
            d.observe("one", X, "one")
            result = d.decide(X, lambda: "two", verify=self.fail)
            self.assertFalse(result.automatic)
            self.assertEqual(result.explanation.label, "one")
            self.assertEqual(d.inspect()["observations"], 1)
            self.assertEqual(d.history(), [])
            self.assertEqual(d.explain({"team": "green"}).reason, "schema")
            with self.assertRaises(ValueError):
                d.decide({}, self.fail)
            with self.assertRaises(ValueError):
                d.calibrate(X, self.fail)
            self.assertEqual(lab.stats()["desk"]["fallback"], 2)

    def test_out_of_order_duplicate_and_conflict(self):
        with Reflex(mode="adaptive") as lab:
            d = register(lab)
            a, b = [d.decide(X, lambda: "two").ticket for _ in range(2)]
            self.assertTrue(d.feedback("b", b, "two"))
            self.assertFalse(d.feedback("b", b, "two"))
            for args in [("b", b, "one"), ("a", b, "two"), ("c", a, "bad"),
                         ("c", "bogus", "one")]:
                with self.assertRaises(ValueError):
                    d.feedback(*args)
            d.feedback("a", a, "one")
            self.assertEqual(d.explain(X).label, "two")
            self.assertEqual(d.history()[-1]["event"], "late")
            d.observe("third", X, "one")
            self.assertFalse(d.observe("third", X, "one"))
            self.assertEqual(d.explain(X).reason, "quarantine")
            d.observe("fourth", X, "two")
            self.assertIsNone(d.explain(X).label)
            d.observe("fifth", X, "two")
            self.assertEqual(d.explain(X).label, "two")

    def test_hard_budget_unavailable_and_expiry(self):
        def timeout():
            raise TimeoutError

        with Reflex(mode="adaptive", audit=Audit(rate=0, budget=1, window=4, max_age=2)) as lab:
            d = register(lab)
            d.observe("first", X, "one")
            self.assertTrue(d.decide(X, self.fail).automatic)
            version = d.version
            self.assertEqual(d.decide(X, lambda: "two", verify=timeout).audit, "unavailable")
            d.rollback(version)
            for _ in range(2):
                r = d.decide(X, lambda: "two", verify=self.fail)
                self.assertEqual(r.audit, "exhausted")
                self.assertFalse(r.automatic)
            self.assertEqual(d.decide(X, lambda: "two").audit, "missing")
            self.assertTrue(d.decide(X, self.fail, verify=lambda: "one").automatic)
            self.assertEqual(d.stats()["audits"], 2)
            self.assertEqual(d.stats(audit_cost=5)["calls"], 14)
            self.assertEqual(d.inspect()["observations"], 2)

    def test_failed_calls_charge_and_never_self_train(self):
        with Reflex(mode="adaptive", audit=Audit(rate=1)) as lab:
            d = register(lab)
            d.observe("a", X, "one")
            with self.assertRaises(ValueError):
                d.decide(X, self.fail, verify=lambda: "bad")
            with self.assertRaises(ValueError):
                d.calibrate(Y, lambda: "bad")
            self.assertEqual(d.stats()["failures"], 2)
            self.assertEqual(d.stats()["calls"], 2)
            self.assertEqual(lab.open("desk").inspect()["observations"], 1)
            with self.assertRaises(RuntimeError):
                d.decide(Y, d.inspect)
            self.assertEqual(d.stats()["fallback"], 1)

    def test_restart_recovery_and_stale_tickets(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "db"
            with Reflex(db, mode="adaptive", audit=Audit(rate=1)) as lab:
                d = register(lab)
                d.observe("a", X, "one")
                d.observe("b", Y, "two")
                ticket = d.decide(Y, lambda: "two", verify=lambda: None).ticket
                r = d.decide(X, lambda: "two", verify=lambda: "two")
                self.assertFalse(r.automatic)
                version = d.version
            with Reflex(db, mode="adaptive") as lab:
                d = lab.open("desk")
                self.assertEqual(d.explain(X).reason, "quarantine")
                self.assertEqual(d.explain(Y).label, "two")
                d.decide(X, lambda: "two", verify=lambda: "two")
                self.assertEqual(d.explain(X).label, "two")
                d.feedback("recent", ticket, "two")
                d.rollback(version)
                with self.assertRaises(ValueError):
                    d.feedback("late", ticket, "two")
                self.assertEqual(d.explain(X).reason, "quarantine")
                self.assertEqual(d.stats()["audits"], 3)
                current = register(lab, "new")
                self.assertIsNone(current.explain(X).label)
                with self.assertRaises(ValueError):
                    current.rollback(version)
                with self.assertRaises(StaleHandle):
                    d.decide(X, self.fail)
                self.assertIsNone(register(lab).explain(X).label)

    def test_atomic_import_and_database_failure(self):
        with Reflex(mode="adaptive") as lab:
            d = register(lab)
            d.observe("a", X, "one")
            d.decide(X, lambda: "one")
            state, v = d.export_state(), d.version
            for field, invalid in [("records", [[]]), ("records", [["request"]]),
                                   ("rules", []), ("name", "else"), ("format", True)]:
                with self.assertRaises(ValueError):
                    d.import_state(json.dumps(dict(json.loads(state), **{field: invalid})))
                self.assertEqual(d.version, v)
            d.observe("b", X, "two")
            d.import_state(state)
            self.assertEqual(d.explain(X).label, "one")
            self.assertEqual(d.export_state(), lab.open("desk").export_state())
            lab._db.execute("PRAGMA query_only=ON")
            with self.assertRaises(sqlite3.OperationalError):
                d.observe("c", X, "two")
            self.assertEqual(d.explain(X).label, "one")

    def test_threads_and_async_path(self):
        with Reflex(mode="adaptive", audit=Audit(enabled=False)) as lab:
            d = register(lab)
            stale = lab.open("desk")
            d.observe("a", X, "one")
            with self.assertRaises(StaleHandle):
                stale.observe("b", X, "two")
            with ThreadPoolExecutor(4) as pool:
                results = list(pool.map(lambda _: d.decide(X, self.fail), range(30)))
            self.assertTrue(all(r.automatic for r in results))
            self.assertTrue(asyncio.run(d.adecide(X, self.fail)).automatic)
            self.assertEqual(d.stats()["automatic"], 31)
            self.assertEqual(d.inspect()["observations"], 1)

    def test_deterministic_sampling_across_reopen(self):
        def run(seed, reopen):
            with Reflex(mode="adaptive", audit=Audit(rate=.12, seed=seed)) as lab:
                d = register(lab)
                d.observe("a", X, "one")
                for i in range(60):
                    if reopen and i == 30:
                        d = lab.open("desk")
                    d.decide(X, self.fail, verify=lambda: "one")
                return d.history()

        self.assertEqual(run(1, False), run(1, True))
        self.assertNotEqual(run(1, True), run(2, True))

    def test_validate_replayed_requests_and_zero_budget(self):
        with Reflex(mode="adaptive", audit=Audit(budget=0, interval=1)) as lab:
            d = register(lab)
            d.observe("one", X, "one")
            result = d.decide(X, lambda: "two", verify=self.fail, learn=False)
            self.assertEqual(result.audit, "exhausted")
            self.assertIsNone(result.ticket)
            self.assertEqual(d.stats()["audits"], 0)
            state = json.loads(d.export_state())
            state["records"].append(state["records"][-1])
            with self.assertRaises(ValueError):
                d.import_state(json.dumps(state))
            self.assertEqual(d.stats()["total"], 1)

    def test_callback_failure_does_not_discard_verified_contradiction(self):
        with Reflex(mode="adaptive", audit=Audit(rate=1)) as lab:
            d = register(lab)
            d.observe("first", X, "one")
            with self.assertRaises(ValueError):
                d.decide(X, lambda: "invalid", verify=lambda: "two")
            self.assertEqual(lab.open("desk").explain(X).reason, "quarantine")
            self.assertEqual(d.stats()["calls"], 2)

    def test_configuration(self):
        for config in [dict(rate=float("nan")), dict(budget=-1), dict(window=1, budget=2),
                       dict(seed=True), dict(interval=0), dict(confirmations=1)]:
            with self.assertRaises(ValueError):
                Audit(**config)
        with self.assertRaises(ValueError):
            Reflex(mode="live")
