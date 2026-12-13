import unittest
from itertools import product

from reflex_decisions import Audit, Reflex
from tests.test_r3 import register, row


class Recovery(unittest.TestCase):
    def test_confident_exception_calibration_and_drift(self):
        with Reflex(mode="adaptive", audit=Audit(seed=12, interval=10)) as lab:
            route = register(lab)
            for bits in map("".join, product("01", repeat=5)):
                if not bits.startswith("1111"):
                    route.observe(bits, row(bits), "L" if bits[0] == "1" else "R")
            x = row("11110")
            self.assertEqual(route.explain(x).label, "L")
            calls = []

            def verify():
                calls.append(True)
                return "R"

            results = [route.calibrate(x, lambda: "R", verify=verify) for _ in range(100)]
            self.assertLess(sum(r.label != "R" for r in results), 10)
            self.assertEqual(len(calls), route.stats()["audits"])
            self.assertEqual(route.inspect()["observations"], 30 + len(calls))
            self.assertTrue(any(e["event"] == "retired" for e in route.history()))
            self.assertEqual(route.explain(x).label, "R")
            for _ in range(20):
                route.decide(x, lambda: "L", verify=lambda: "L")
            self.assertEqual(route.explain(x).label, "L")
            self.assertEqual(route.explain(row("00000")).label, "R")
            self.assertEqual(route.stats()["alarms"], 2)

    def test_retired_branch_needs_distinct_new_witnesses(self):
        with Reflex(mode="adaptive", support=2, minimum=2) as lab:
            d = lab.register("route", {"region": ["east", "west"], "n": ["1", "2", "3"]},
                             ["accept", "review"])
            x = [dict(region="east", n=str(i)) for i in [1, 2]]
            for i, features in enumerate(x):
                d.observe(str(i), features, "accept")
            for i, features in enumerate(x):
                for j in range(2):
                    d.observe(f"change{i}{j}", features, "review")
                if i == 0:
                    d.observe("repeat", features, "review")
                    self.assertTrue(d.inspect()["retired"])
            self.assertEqual(d.inspect()["retired"], [])
            self.assertEqual(d.history()[-1]["event"], "path_revalidated")
