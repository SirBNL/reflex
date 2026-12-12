from contextlib import redirect_stdout
from io import StringIO
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from reflex_lab import Reflex
from reflex_lab.__main__ import demo, NAME, PROBE
from reflex_lab.evaluate import benchmark, Policy, score
from reflex_lab.sim import CODING, DOMAINS
from reflex_lab.sim.core import run


class SimulatorTests(unittest.TestCase):
    def test_independent_checks_have_one_valid_answer(self):
        for domain in DOMAINS:
            for step, spec in domain.steps.items():
                for vs in product(*spec.schema.values()):
                    x = dict(zip(spec.schema, vs))
                    if step == "project" and x["js"] == x["py"] == "no":
                        continue  # no manifest is outside the generated repository population
                    for rev in (1, 2):
                        valid = [y for y in spec.labels if domain.check(step, x, rev, y)]
                        self.assertEqual(valid, [domain.agent(step, x, rev)], (step, x))

    def test_variable_workflows_and_failure_paths(self):
        for domain in DOMAINS:
            sessions = [run(domain, 1, "shift", i, lambda step, x, fallback: fallback())
                        for i in range(300)]
            self.assertEqual({len(s.receipts) for s in sessions}, {3, 4})
            self.assertEqual({s.attempts[0] for s in sessions}, domain.tools.keys())
            self.assertTrue(any(s.failed and s.recovered for s in sessions))
            self.assertTrue(any(s.failed and s.artifact is None for s in sessions))
            self.assertTrue(any(not good for s in sessions for _, _, _, good in s.receipts))

    def test_policy_change_per_domain(self):
        for domain in DOMAINS:
            changed = False
            for i in range(100):
                a, b = [run(domain, rev, "shift", i, lambda k, x, f: f()) for rev in (1, 2)]
                changed |= a.receipts != b.receipts
            self.assertTrue(changed)

    def test_scoring_never_teaches_even_on_fallback(self):
        with Reflex(mode="adaptive") as lab:
            p = Policy("reflex", CODING, 1, lab)
            p.learn = self.fail
            for i in range(20):
                counts = score(p, CODING, 1, i, "adversarial", set(), [])
                self.assertEqual(counts["total"], counts["calls"])
            self.assertTrue(all(not d.inspect()["observations"] for d in p.models.values()))

    def test_paired_reproducibility_and_accounting(self):
        def small():
            result = benchmark((7,), (CODING,), windows=1, batch=24, samples=("shift",) * 12)
            return [r["summary"] for r in result["systems"].values()]

        a, b = small(), small()
        for x, y in zip(a, b, strict=True):
            for field in ("windows", "slices", "wrong", "calls", "success"):
                self.assertEqual(x[field], y[field])
            self.assertEqual(x["calibration_calls"], a[0]["calibration_calls"])
            self.assertEqual(x["verified"], a[0]["verified"])
            self.assertEqual(x["total"], a[0]["total"])
            self.assertEqual(x["calls"] + x["automatic"], x["total"])
            self.assertEqual(x["windows"][2]["automatic"], 0)
        self.assertIsNone(a[0]["conditional_error"])
        self.assertEqual(a[1]["unseen_auto"], 0)
        self.assertGreater(a[3]["automatic"], 0)

    def test_demo_and_restart(self):
        with TemporaryDirectory() as tmp:
            db = Path(tmp) / "demo.sqlite3"
            with redirect_stdout(StringIO()) as output:
                demo(db)
            self.assertIn("automatic | npm", output.getvalue())
            self.assertIn("fallback  | pnpm", output.getvalue())
            with Reflex(db) as lab:
                self.assertEqual(lab.open(NAME).explain(PROBE).label, "pnpm")
                self.assertGreater(lab.stats()[NAME]["automatic"], 0)
