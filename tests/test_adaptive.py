from itertools import product
import unittest

from reflex_lab.adaptive import Activation, Adaptive, Contract


def model(names="abcde", support=3, minimum=4, depth=3):
    return Adaptive(Contract.create({n: ["0", "1"] for n in names}, ["L", "R"], "1"),
                    Activation(support, minimum, depth))


def row(bits):
    return dict(zip("abcde", bits))


class RuleTests(unittest.TestCase):
    def test_missing_conditional_pair(self):
        learner = model(support=5)
        for bits in map("".join, product("01", repeat=5)):
            if not bits.startswith("111"):
                learner.add(bits, row(bits), "L" if bits[0] == "1" else "R")
        # Every global pair occurs, but no witness for b=c=1 inside a=1.
        self.assertIsNone(learner.predict(row("11100")).label)

    def test_nested_exception_and_recovery(self):
        learner = model()
        for bits in map("".join, product("01", repeat=5)):
            learner.add(bits, row(bits), "R" if bits.startswith("111") else "L")
        d = learner.predict(row("11100"))
        self.assertEqual(d.label, "R")
        self.assertEqual(d.rules[0].when, (("a", "1"), ("b", "1"), ("c", "1")))
        self.assertEqual(learner.predict(row("11000")).label, "L")

    def test_competing_hypotheses(self):
        m = model(support=4)
        for bits in map("".join, product("01", repeat=5)):
            if bits[:2] != "11":
                m.add(bits, row(bits), "L" if bits[0] == "1" else "R")
        self.assertEqual(m.predict(row("11010")).reason, "disagreement")

    def test_repeated_context_cannot_activate_generalization(self):
        m = model()
        for i in range(10):
            m.add(str(i), row("11111"), "R")
        self.assertEqual(m.predict(row("11111")).reason, "exact")
        self.assertEqual(m.predict(row("01111")).reason, "warmup")
        m.add("conflict", row("11111"), "L")
        self.assertEqual(m.predict(row("11111")).reason, "conflict")

    def test_falsifying_unobserved_triple(self):
        m = model(support=5)
        for bits in map("".join, product("01", repeat=5)):
            if not bits.startswith("1111"):
                m.add(bits, row(bits), "L" if bits.startswith("1") else "R")
        # A rare three-feature exception inside a branch can evade pair checks.
        x = row("11110")
        self.assertEqual(m.predict(x).label, "L")
        m.add("correction", x, "R")
        self.assertIsNone(m.predict(x).label)

    def test_xor(self):
        m = model()
        for bits in map("".join, product("01", repeat=5)):
            m.add(bits, row(bits), "L" if bits[0] == bits[1] else "R")
        self.assertEqual(m.predict(row("01110")).label, "R")
        self.assertEqual(m.predict(row("11000")).label, "L")
