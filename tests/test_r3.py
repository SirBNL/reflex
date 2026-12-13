from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from reflex_lab import Reflex, evaluate
from reflex_lab.compare import DEVELOPMENT, FINAL, Measured, acquire, compare, trial
from reflex_lab.r3 import ReflexV3, StopCalibration
from reflex_lab.sim import CODING
from reflex_lab.sim.core import Domain, Spec

BINARY = ("0", "1")
LABELS = ("L", "R")


def register(lab, revision="1", names="abcde"):
    return lab.register("choice", {n: BINARY for n in names}, LABELS, revision=revision)


def row(bits):
    return dict(zip("abcdefg", bits))


class ConditionalTests(unittest.TestCase):
    def test_pure_triple_and_incremental_counterexample(self):
        with ReflexV3() as lab:
            route = register(lab, names="abcdefg")
            target = row("1110000")
            for bits in map("".join, product("01", repeat=7)):
                if row(bits) != target:
                    route.observe(bits, row(bits), "R" if bits.startswith("111") else "L")
            proposal = route.explain(target)
            self.assertEqual(proposal.label, "R")
            self.assertEqual(len(proposal.rules[0].when), 3)
            route.observe("exception", target, "L")
            self.assertEqual(route.explain(target).label, "L")
            route.observe("conflicting", target, "R")
            self.assertEqual(route.explain(target).reason, "conflict")

    def test_new_pair_and_disagreeing_branches(self):
        for reason in ("novel_pair", "disagreement"):
            with self.subTest(reason=reason), ReflexV3() as lab:
                route = register(lab)
                for bits in map("".join, product("01", repeat=5)):
                    missing = bits[1:3] if reason == "novel_pair" else bits[:2]
                    if missing != "11":
                        route.observe(bits, row(bits), LABELS[int(bits[0])])
                self.assertEqual(route.explain(row("11100")).reason, reason)

    def test_pair_seen_only_with_another_label_is_insufficient(self):
        with ReflexV3() as lab:
            route = register(lab)
            for bits in map("".join, product("01", repeat=5)):
                if not bits.startswith("111") and bits != "01111":
                    route.observe(bits, row(bits), LABELS[int(bits[0])])
            # b=c=1 has three L witnesses, below the competing-rule threshold.
            self.assertEqual(route.explain(row("11100")).reason, "novel_pair")

    def test_hidden_exception_still_requires_external_evidence(self):
        with ReflexV3(mode="adaptive") as lab:
            route = register(lab)
            for bits in map("".join, product("01", repeat=5)):
                if not bits.startswith("1111"):
                    route.observe(bits, row(bits), "L" if bits[0] == "1" else "R")
            x = row("11110")
            # Known failure shared with R2. Pair coverage cannot certify a triple.
            self.assertEqual(route.explain(x).label, "L")
            route.observe("exception", x, "R")
            self.assertEqual(route.explain(x).label, "R")

    def test_restart_rollback_and_cold_switch(self):
        x = row("00000")
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "sdk.db"
            with Reflex(path) as old:
                register(old).observe("old", x, "R")
            with ReflexV3(path) as lab:
                with self.assertRaises(ValueError):
                    lab.open("choice")
                route = register(lab)
                self.assertIsNone(route.explain(x).label)
                route.observe("new", x, "L")
                version = route.version
                route.observe("bad", x, "R")
                route.rollback(version)
            with ReflexV3(path) as lab:
                route = lab.open("choice")
                self.assertEqual(route.explain(x).label, "L")
                self.assertIsNone(register(lab, "2").explain(x).label)
                self.assertEqual(route.explain(x).reason, "stale")


class SamplingTests(unittest.TestCase):
    def test_lazy_acquisition_cost_and_no_self_training(self):
        with ReflexV3(mode="adaptive") as lab:
            route = register(lab)
            x = row("00000")
            route.begin_batch(100)
            self.assertEqual(route.calibrate(x, lambda: "L"), ("L", True))
            self.assertFalse(route.decide(x, lambda: "R").automatic)
            self.assertEqual(route.inspect()["observations"], 0)
            route.observe("verified", x, "L")
            self.assertEqual(route.calibrate(x, self.fail), ("L", False))
            self.assertTrue(route.decide(x, self.fail).automatic)
            self.assertEqual(route.inspect()["observations"], 1)
            with self.assertRaises(ValueError):
                route.calibrate(row("11111"), lambda: "invalid")
            stats = route.economics()
            self.assertEqual(stats["calibration_calls"], 2)
            self.assertEqual(stats["fallback"], 1)
            self.assertEqual(stats["net_calls_saved"], -1)
            self.assertGreater(stats["decide_ns"], 0)
            route.observe("conflict", x, "R")
            for bad in (x, {}):
                with self.assertRaises(StopCalibration):
                    route.calibrate(bad, self.fail)

    def test_horizon_stops_purchases(self):
        for remaining in (1, 100):
            with ReflexV3(mode="adaptive") as lab:
                route = register(lab)
                for i in range(2):
                    route.begin_batch(100)
                    route.calibrate(row(str(i) * 5), lambda: "L")
                route.begin_batch(remaining)
                self.assertAlmostEqual(route.marginal_calls_saved, remaining / 4.5)
                if remaining == 1:
                    with self.assertRaises(StopCalibration):
                        route.calibrate(row("10101"), self.fail)
                else:
                    self.assertTrue(route.calibrate(row("10101"), lambda: "R")[1])

    def test_rejected_receipts_cost_and_skipped_labels_stay_hidden(self):
        requests = []

        def agent(*args):
            requests.append(args)
            self.assertLessEqual(len(requests), 2)
            return "L"

        def check(*args):
            return len(requests) >= 2

        domain = Domain("tiny", {"step": Spec(LABELS, {"a": BINARY})}, {},
                        lambda s: s.choose("step", a="0"), agent, check)
        with ReflexV3(mode="adaptive") as lab:
            policy = Measured("r3", domain, 1, lab, {})
            costs, steps, _ = acquire(policy, domain, 1, 0, 1, set(), "r3", 100)
            self.assertEqual(costs["calibration_calls"], 2)
            self.assertEqual(steps, {"step": 2})
            self.assertEqual(costs["verified"], 1)
            self.assertEqual(policy.models["step"].inspect()["observations"], 1)


class ComparisonTests(unittest.TestCase):
    def test_r2_counts_match_frozen_driver(self):
        options = dict(windows=2, samples=("temporal", "shift", "adversarial") * 5)
        original = evaluate.trial("reflex", CODING, 17, [], **options)
        timings = dict(prediction=[], decide=[])
        replay = trial("r2", CODING, 17, timings, **options)
        self.assertEqual(evaluate.metrics(original["counts"]), evaluate.metrics(replay["counts"]))

    def test_paired_streams_and_accounting(self):
        self.assertFalse(set(DEVELOPMENT) & set(FINAL))
        data = compare((17,), (CODING,), windows=2, samples=("temporal", "shift") * 6)
        summaries = {k: v["summary"] for k, v in data["systems"].items()}
        self.assertEqual(summaries["agent"]["calibration_calls"], 0)
        self.assertEqual(summaries["cache_unique"]["unseen_auto"], 0)
        self.assertLess(summaries["r3"]["calibration_calls"], summaries["r2"]["calibration_calls"])
        for name, result in summaries.items():
            n = result["total"]
            self.assertEqual(n, result["automatic"] + result["calls"])
            self.assertEqual(result["prediction"]["n"], n)
            self.assertEqual(result["windows"][3]["automatic"], 0)
            self.assertEqual(result["windows"][-1]["cumulative_net"],
                             n - result["calls"] - result["calibration_calls"])
            if name.startswith("r"):
                self.assertEqual(result["decide"]["n"], n)
