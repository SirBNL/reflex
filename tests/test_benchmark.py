from collections import Counter
import unittest

from reflex_decisions import Audit, Reflex
from reflex_decisions.benchmark import (DEV, FINAL, SYSTEMS, Sealed, common_probe, economics,
                                        stress, workflow)
from reflex_lab import compare
from reflex_lab.sim import CODING
from tests.test_r3 import register, row
from reflex_lab.r3 import ReflexV3
from itertools import product


class Protocol(unittest.TestCase):
    def test_selective_blind_spot_frozen(self):
        with ReflexV3(mode="adaptive") as lab:
            d = register(lab)
            for bits in map("".join, product("01", repeat=5)):
                if not bits.startswith("1111"):
                    d.observe(bits, row(bits), "L" if bits[0] == "1" else "R")
            answers = [d.calibrate(row("11110"), self.fail) for _ in range(100)]
            self.assertEqual(answers.count(("L", False)), 100)
            self.assertEqual(d.economics()["calibration_calls"], 0)

    def test_no_scored_learning_even_on_paid_audit(self):
        with Reflex(mode="adaptive", audit=Audit(rate=1)) as lab:
            policy = Sealed(CODING, 1, lab, [])
            x = dict(stack="web", lock="npm", workspace="yes", os="linux", region="north")
            d = policy.models["packages"]
            d.observe("bad", x, "pnpm")
            self.assertIsNone(policy.predict("packages", x))
            self.assertEqual(d.inspect()["observations"], 1)
            self.assertEqual(d.stats()["audits"], 1)
            self.assertEqual(d.explain(x).label, "pnpm")

    def test_paired_costs_and_common_denominator(self):
        self.assertFalse(set(DEV) & set(FINAL))
        self.assertFalse(set(FINAL) & set(compare.FINAL))
        options = dict(windows=1, samples=("temporal", "shift") * 3)
        rows = [economics(workflow(s, CODING, DEV[0], dict(prediction=[], decide=[]),
                                   **options)) for s in SYSTEMS]
        for r in rows:
            self.assertEqual(r["total"], rows[0]["total"])
            self.assertEqual(r["calls"] + r["automatic"], r["total"])
            self.assertEqual(r["equivalent"], r["calls"] + r["calibration_calls"] + r["audits"])
        probe = common_probe(CODING, DEV[0])
        self.assertEqual(len({r["n"] for r in probe.values()}), 1)
        self.assertEqual(probe["cache_unique"]["auto"], 0)
        self.assertEqual(probe["v1"]["auto"], probe["v1_off"]["auto"])
        self.assertIsNone(economics(Counter(total=1, calls=1))["conditional_error"])

    def test_online_holdout_and_censoring(self):
        off = stress("v1_off", "abrupt", 10, 40)
        self.assertEqual(off["wrong"], 30)
        self.assertIsNone(off["changes"][0]["detection"])
        on = stress("v1", "abrupt", 10, 400)
        self.assertIsNotNone(on["changes"][0]["recovery"])
        self.assertLess(on["wrong"], 20)
        delayed = stress("v1", "noisy_delayed", 10, 400)
        self.assertLessEqual(delayed["audits"], 80)
        self.assertLessEqual(delayed["audits"], delayed["calls"])
