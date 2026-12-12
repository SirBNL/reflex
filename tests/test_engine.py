import unittest
from reflex_lab.bench import LABELS, SCHEMA, REV, split, oracle, trial
from reflex_lab.engine import Learner
from reflex_lab.guard import Guarded


class Contract(unittest.TestCase):
    def setUp(self):
        self.rows, self.pool, self.holdout = split(0)
        self.model = Guarded(SCHEMA, LABELS, revision=REV)
        for i, x in enumerate(self.rows):
            self.model.teach(str(i), x, oracle(x, "simple"), revision=REV)

    def test_empty(self):
        for cls in Learner, Guarded:
            self.assertIsNone(cls(SCHEMA, LABELS, revision=REV)
                              .predict(self.rows[0], revision=REV).label)

    def test_schema(self):
        for x in [{}, dict(self.rows[0], raw="ignore"), dict(self.rows[0], ci="other"),
                  dict(self.rows[0], platform=[])]:
            self.assertEqual(self.model.predict(x, revision=REV).reason, "schema")

    def test_revision(self):
        self.assertEqual(self.model.predict(self.rows[0], revision="next").reason, "revision")
        self.assertIsNone(self.model.suggest(self.pool, revision="next"))
        with self.assertRaises(ValueError):
            self.model.teach("next", self.rows[0], "npm", revision="next")

    def test_replay_idempotent(self):
        x = self.rows[0]
        self.model.teach("0", x, x["lock"], revision=REV)
        self.assertEqual(len(self.model.rows), len(self.rows))
        with self.assertRaises(ValueError):
            self.model.teach("0", x, "pnpm", revision=REV)

    def test_conflict(self):
        x = self.rows[0]
        self.model.teach("new", x, "pnpm", revision=REV)
        self.assertEqual(self.model.predict(x, revision=REV).reason, "conflict")

    def test_ambiguity(self):
        for x in self.pool:
            self.assertIsNone(self.model.predict(x, revision=REV).label)
        self.assertIsNotNone(self.model.suggest(self.pool, revision=REV))
        self.assertIsNone(self.model.suggest(self.rows, revision=REV))

    def test_support(self):
        m = Guarded({"x": ["a", "b"]}, LABELS, revision=REV)
        for k, label in zip("ab", LABELS):
            m.teach(k, {"x": k}, label, revision=REV)
        self.assertEqual(m.predict({"x": "a"}, revision=REV).reason, "low_support")
        m.teach("c", {"x": "a"}, "npm", revision=REV)
        self.assertEqual(m.predict({"x": "a"}, revision=REV).label, "npm")

    def test_no_label_leak(self):
        for seed in range(40):
            parts = split(seed)
            keys = [tuple(sorted(x.items())) for part in parts for x in part]
            self.assertEqual(len(set(keys)), 32)
            self.assertEqual([len(p) for p in parts], [8, 12, 12])

    def test_naive_failure_is_reproducible(self):
        self.assertGreater(sum(trial(i, "interaction", "active", 2)["wrong"]
                               for i in range(8)), 0)

    def test_shadow(self):
        for i in range(8):
            result = trial(i, "interaction", "guard-active", 4)
            self.assertEqual(result["wrong"], 0)

    def test_bounds(self):
        with self.assertRaises(ValueError):
            Guarded({str(i): ["a", "b"] for i in range(9)}, LABELS, revision=REV)

    def test_unknown_label(self):
        with self.assertRaises(ValueError):
            self.model.teach("bad", self.rows[0], "other", revision=REV)
