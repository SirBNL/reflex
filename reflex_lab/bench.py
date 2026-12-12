"""Illustrative sensitivity test. Never uses private data or a live agent."""
from itertools import product
from random import Random
from collections import Counter
import json
from .engine import Learner
from .guard import Guarded

REV = "toy-1"
SCHEMA = dict(lock=["npm", "pnpm"], hint=["npm", "pnpm"], ci=["npm", "pnpm"],
              workspace=["one", "many"], platform=["linux", "mac"])
LABELS = ["npm", "pnpm"]


def oracle(x, task):
    # Synthetic labels only. No package manager is run.
    if task == "exception" and x["workspace"] == "many" and x["platform"] == "mac":
        return x["hint"]
    if task == "interaction" and x["workspace"] == "many":
        return x["hint"]
    return x["lock"]


def split(seed):
    rng = Random(seed)
    universe = [dict(zip(SCHEMA, v)) for v in product(*SCHEMA.values())]
    train = [x for x in universe if x["lock"] == x["hint"] == x["ci"]]
    others = [x for x in universe if x not in train]
    rng.shuffle(others)
    # Known combinations are excluded from both the challenge pool and evaluation.
    return train, others[:12], others[12:]


def trial(seed, task, policy, budget):
    train, pool, holdout = split(seed)
    model = (Guarded if policy.startswith("guard") else Learner)(SCHEMA, LABELS, revision=REV)
    for i, x in enumerate(train):
        model.teach(str(i), x, oracle(x, task), revision=REV)
    for i in range(budget):
        index = model.suggest(pool, revision=REV) if policy.endswith("active") else None
        x = pool.pop(index if index is not None else 0)
        model.teach(f"q{i}", x, oracle(x, task), revision=REV)
    counts = Counter(total=len(holdout))
    for x in holdout:
        pred = model.predict(x, revision=REV).label
        if pred is not None:
            counts["routed"] += 1
            counts["wrong"] += pred != oracle(x, task)
    return counts


def report():
    rows = []
    for task, budget in product(["simple", "interaction", "exception"], [0, 1, 2, 4, 8]):
        for policy in ("passive", "active", "guard-passive", "guard-active"):
            c = sum((trial(i, task, policy, budget) for i in range(40)), Counter())
            rows.append(dict(task=task, policy=policy, extra_labels_per_run=budget,
                             total=c["total"], routed=c["routed"], wrong=c["wrong"],
                             coverage=round(c["routed"]/c["total"], 4),
                             precision=round(1-c["wrong"]/c["routed"], 4)
                             if c["routed"] else None))
    return dict(note="Synthetic repeated splits, 40 seeds, 32 unique settings. No cost estimates.", rows=rows)


if __name__ == "__main__":
    print(json.dumps(report(), indent=2))
