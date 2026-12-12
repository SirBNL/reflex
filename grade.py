"""Public development gate for R1. Run from project root on reviewed code."""
from collections import Counter
import importlib.util
import json
from pathlib import Path
from reflex_lab.bench import LABELS, SCHEMA, REV, split, oracle
from reflex_lab.guard import Guarded


def evaluate(cls, task, seeds, budget=4):
    total = Counter()
    for seed in seeds:
        train, pool, test = split(seed)
        m = cls(SCHEMA.copy(), LABELS.copy(), revision=REV)
        for i, x in enumerate(train):
            m.teach(str(i), x.copy(), oracle(x, task), revision=REV)
        for i in range(budget):
            pos = m.suggest([x.copy() for x in pool], revision=REV)
            if pos is None:
                pos = 0
            if type(pos) is not int or not 0 <= pos < len(pool):
                raise ValueError("invalid pool index")
            x = pool.pop(pos)
            m.teach(f"q{i}", x.copy(), oracle(x, task), revision=REV)
        for x in test:
            total["total"] += 1
            d = m.predict(x.copy(), revision=REV)
            if not d.reason or (d.label is not None and d.label not in LABELS):
                raise ValueError("invalid decision")
            if d.label is not None:
                total["routed"] += 1
                total["wrong"] += d.label != oracle(x, task)
    n = total["routed"]
    return dict(total=total["total"], routed=n, wrong=total["wrong"],
                coverage=n/total["total"], error=total["wrong"]/n if n else None)


def gate(results):
    return all(r["coverage"] >= c and r["error"] is not None and r["error"] <= e
               for r, c, e in [(results["simple"], .70, .01),
                               (results["interaction"], .30, .01),
                               (results["exception"], .25, .15)])


if __name__ == "__main__":
    if importlib.util.find_spec("reflex_lab.candidate"):
        from reflex_lab.candidate import Candidate
    else:
        Candidate = Guarded
    results = {t: evaluate(Candidate, t, range(40))
               for t in ("simple", "interaction", "exception")}
    print(json.dumps(dict(model=Candidate.__name__, tasks=results,
                          development_gate=gate(results)), indent=2))
