from unittest import TestCase
from grade import gate, evaluate
from reflex_lab.guard import Guarded

class GateTests(TestCase):
    def test_silence_fails(self):
        self.assertFalse(gate(dict.fromkeys(["simple","interaction","exception"],
                                             {"coverage": 0, "error": None})))

    def test_blind_spot(self):
        result = evaluate(Guarded, "exception", range(40))
        self.assertEqual((result["routed"], result["wrong"]), (308, 83))
