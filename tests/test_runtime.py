import tempfile
import unittest
from pathlib import Path

from reflex_lab import Reflex

SCHEMA = {k: ["0", "1"] for k in "abcd"}
LABELS = ["left", "right"]


def features(bits):
    return dict(zip(SCHEMA, bits))


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "lab.db"

    def test_counterexample_across_restart(self):
        x = features("1100")
        with Reflex(self.path, mode="adaptive", support=3, minimum=4) as lab:
            d = lab.register("route", SCHEMA, LABELS, revision="v1")
            for bits in ("1000", "1001", "1010", "0100", "0000", "1101", "1110"):
                d.observe(bits, features(bits), "left" if bits.startswith("1") else "right")
            self.assertEqual(d.explain(x).label, "left")
            d.observe("exception", x, "right")
        with Reflex(self.path, mode="adaptive", support=3, minimum=4) as lab:
            d = lab.register("route", SCHEMA, LABELS, revision="v1")
            self.assertIsNone(d.explain(x).label)
            self.assertEqual(d.decide(x, lambda: "right").label, "right")

    def trained(self, lab):
        d = lab.register("route", SCHEMA, LABELS, revision="v1")
        for i in range(16):
            d.observe(str(i), features("1100"), "left")
        return d

    def test_default_shadow_never_learns_from_fallback(self):
        with Reflex(self.path) as lab:
            d = self.trained(lab)
            version = d.version
            r = d.decide(features("1100"), lambda: "right")
            self.assertFalse(r.automatic)
            self.assertEqual((r.label, r.explanation.label), ("right", "left"))
            self.assertEqual(d.version, version)
            self.assertEqual(d.inspect()["conflicts"], 0)

    def test_observe_mode_and_stats(self):
        with Reflex(self.path, mode="observe") as lab:
            d = self.trained(lab)
            self.assertEqual(d.decide(features("1100"), lambda: "right").explanation.reason, "observe")
        with Reflex(self.path, mode="adaptive") as lab:
            d = lab.open("route")
            self.assertTrue(d.decide(features("1100"), self.fail).automatic)
            self.assertEqual(lab.stats()["route"]["fallback"], 1)
            self.assertEqual(lab.stats()["route"]["automatic"], 1)

    def test_rollback_and_conflict_recovery(self):
        with Reflex(self.path) as lab:
            d = self.trained(lab)
            before = d.version
            d.observe("bad", features("1100"), "right")
            self.assertEqual(d.explain(features("1100")).reason, "conflict")
            d.rollback(before)
            self.assertGreater(d.version, before)
            self.assertEqual(d.history()[-1][1], f"rollback {before}")
        with Reflex(self.path) as lab:
            self.assertEqual(lab.open("route").explain(features("1100")).label, "left")

    def test_stale_revision_and_no_resurrection(self):
        with Reflex(self.path, mode="adaptive") as lab:
            d = self.trained(lab)
            new = lab.register("route", SCHEMA, LABELS, revision="v2")
            self.assertEqual(d.decide(features("1100"), lambda: "right").explanation.reason, "stale")
            with self.assertRaises(ValueError):
                d.observe("x", features("1100"), "left")
            with self.assertRaises(ValueError):
                new.rollback(d.version)
            again = lab.register("route", SCHEMA, LABELS, revision="v1")
            self.assertEqual(again.explain(features("1100")).reason, "warmup")

    def test_schema_invalidation_and_fallback(self):
        with Reflex(self.path, mode="adaptive") as lab:
            old = self.trained(lab)
            new = lab.register("route", dict(SCHEMA, z=["0"]), LABELS, revision="v1")
            self.assertEqual(new.inspect()["observations"], 0)
            self.assertEqual(new.decide(features("1100"), lambda: "right").explanation.reason, "schema")
            self.assertEqual(old.explain(features("1100")).reason, "stale")

    def test_replay_and_invalid_events(self):
        with Reflex() as lab:
            d = self.trained(lab)
            v = d.version
            d.observe("0", features("1100"), "left")
            for event, x, label in [("0", features("1111"), "left"), ("1", {}, "left"),
                                    ("2", features("1100"), "unknown"), ("", features("1100"), "left")]:
                with self.assertRaises(ValueError):
                    d.observe(event, x, label)
            self.assertEqual(d.version, v)
            with self.assertRaises(ValueError):
                d.decide({}, lambda: "bogus")

    def test_import_recompiles_and_is_atomic(self):
        import json
        with Reflex() as lab:
            bundle = self.trained(lab).export_rules()
        with Reflex(self.path) as lab:
            d = lab.register("route", SCHEMA, LABELS, revision="v1")
            d.import_rules(bundle)
            self.assertEqual(d.export_rules(), bundle)
            for field in ("format", "rules", "activation", "name", "events", "contract"):
                bad = dict(json.loads(bundle), **{field: "untrusted"})
                with self.assertRaises(ValueError):
                    d.import_rules(json.dumps(bad))
            self.assertEqual(d.export_rules(), bundle)
            self.assertEqual(len(d.history()), 2)
        with Reflex(self.path) as lab:
            self.assertEqual(lab.open("route").export_rules(), bundle)

    def test_limits_and_reopen(self):
        for config in (dict(mode="auto"), dict(minimum=0), dict(depth=5), dict(support=True)):
            with self.assertRaises(ValueError):
                Reflex(**config)
        with Reflex(self.path, support=5, minimum=20) as lab:
            self.trained(lab)
        with Reflex(self.path) as lab:
            self.assertEqual(lab.open("route").explain(features("1100")).reason, "warmup")

    def test_contract_validation(self):
        with Reflex() as lab:
            for schema in ({}, {"x": []}, {"x": [None]}, {"x": "abc"}):
                with self.assertRaises(ValueError):
                    lab.register("route", schema, LABELS, revision="1")
            d = self.trained(lab)
            for x in (None, {}, dict(features("1100"), a=[]), features("XXXX")):
                self.assertEqual(d.explain(x).reason, "schema")
