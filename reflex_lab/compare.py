"""Paired, offline R3 comparison using the frozen R2 workflow and scorer."""
from argparse import ArgumentParser
from collections import Counter
import json
from math import ceil
from pathlib import Path
from random import Random
from time import perf_counter_ns

from .evaluate import BATCH, SAMPLES, WINDOWS, Policy, key, metrics, score
from .r3 import ReflexV3, StopCalibration
from .runtime import Reflex
from .sim import DOMAINS
from .sim.core import Domain, Session

DEVELOPMENT = (31001, 31002)
FINAL = (73001, 73002, 73003)
SYSTEMS = ("agent", "cache", "cache_unique", "r2", "r3_fixed", "r3")


class Measured(Policy):
    """Time the model and SDK separately. score() invokes the real fallback lazily."""

    def __init__(self, system, domain, revision, lab, timings):
        baseline = {"agent": "agent", "cache": "cache", "cache_unique": "cache"}
        super().__init__(baseline.get(system, "reflex"), domain, revision, lab)
        self.timings = timings

    def predict(self, step, x):
        if self.system != "reflex":
            start = perf_counter_ns()
            label = super().predict(step, x)
            self.timings["prediction"].append(perf_counter_ns() - start)
            return label
        route = self.models[step]
        start = perf_counter_ns()
        label = route._model.predict(x).label
        self.timings["prediction"].append(perf_counter_ns() - start)

        # A local constant isolates SDK overhead from simulated agent work.
        def fallback():
            return route.contract.labels[0]

        start = perf_counter_ns()
        result = route.decide(x, fallback)
        self.timings["decide"].append(perf_counter_ns() - start)
        routed = result.label if result.automatic else None
        if routed != label:
            raise AssertionError("SDK and prediction disagree")
        return routed


def acquire(policy, domain, rev, base, window, seen, system, remaining):
    costs, by_step = Counter(), Counter()
    estimates = {}
    if system == "r3":
        for step, route in policy.models.items():
            route.begin_batch(remaining)
            estimates[step] = route.marginal_calls_saved

    def select(step, x, fallback):
        if system == "r3":
            label, paid = policy.models[step].calibrate(x, fallback)
        elif system == "cache_unique" and key(step, x) in policy.cache:
            label, paid = policy.cache[key(step, x)], False
        else:
            label, paid = fallback(), True
        purchased.append(paid)
        return label

    for i in range((window - 1) * BATCH, window * BATCH):
        purchased = []
        session = Session(domain, rev, "train", Random(base + i), select)
        try:
            domain.workflow(session)
        except StopCalibration:
            # Keep all paid prefix receipts. No free oracle for a skipped step.
            costs["truncated"] += 1
        if session.calls != sum(purchased):
            raise AssertionError("unaccounted requests")
        costs["calibration_calls"] += session.calls
        for paid, (step, x, label, ok) in zip(purchased, session.receipts, strict=True):
            if paid:
                by_step[step] += 1
                if ok:
                    policy.learn(step, str(i), x, label)
                    seen.add(key(step, x))
                    costs["verified"] += 1
    return costs, by_step, estimates


def trial(system: str, domain: Domain, seed: int, timings: dict, *,
          windows=WINDOWS, samples=SAMPLES) -> dict:
    lab_type = ReflexV3 if system.startswith("r3") else Reflex
    rows, total, budgets = [], Counter(), Counter()
    slices = {s: Counter() for s in dict.fromkeys(samples)}
    with lab_type(mode="adaptive") as lab:
        for rev in (1, 2):
            start = perf_counter_ns()
            policy = Measured(system, domain, rev, lab, timings)
            total["learning_ns"] += perf_counter_ns() - start
            seen = set()
            base = seed * 1_000_000 + rev * 100_000
            revision_costs = Counter()
            for window in range(windows + 1):
                counts, estimates = Counter(), {}
                if window and system != "agent":
                    start = perf_counter_ns()
                    costs, by_step, estimates = acquire(
                        policy, domain, rev, base, window, seen, system,
                        (windows - window + 1) * len(samples))
                    total["learning_ns"] += perf_counter_ns() - start
                    revision_costs.update(by_step)
                    counts.update(costs)
                for i, sample in enumerate(samples):
                    c = score(policy, domain, rev, base + 10000 + window * len(samples) + i,
                              sample, seen, [])
                    counts.update(c)
                    slices[sample].update(c)
                total.update(counts)
                rows.append(dict(revision=rev, window=window, counts=counts, estimates=estimates))
            if system == "r3":
                for step, route in policy.models.items():
                    if route.costs.calibration_calls != revision_costs[step]:
                        raise AssertionError("SDK and simulator charges disagree")
            budgets.update(revision_costs)
    return dict(seed=seed, domain=domain.name, counts=total, windows=rows, slices=slices,
                calibration_by_step=budgets)


def economics(c):
    net = c["automatic"] - c["calibration_calls"]
    return dict(**metrics(c), net_calls_saved=net, net_reduction=round(net / c["total"], 6),
                truncated=c["truncated"])


def latency(values):
    if values:
        return dict(n=len(values), mean_us=round(sum(values) / len(values) / 1000, 3),
                    p95_us=round(sorted(values)[ceil(.95 * len(values)) - 1] / 1000, 3))


def summarize(trials, timings):
    total = sum((t["counts"] for t in trials), Counter())
    windows, cumulative, recovery = [], Counter(), None
    for group in zip(*(t["windows"] for t in trials), strict=True):
        c = sum((g["counts"] for g in group), Counter())
        cumulative.update(c)
        rev, w = group[0]["revision"], group[0]["window"]
        windows.append(dict(revision=rev, window=w, **economics(c),
                            cumulative_net=cumulative["automatic"] - cumulative["calibration_calls"]))
        if rev == 2 and recovery is None and c["automatic"] >= .30 * c["total"]:
            recovery = dict(window=w, calibration_tasks_offered=w * BATCH,
                            pooled_calls=sum(r["calibration_calls"] for r in windows
                                             if r["revision"] == 2))
    slices = {s: metrics(sum((t["slices"][s] for t in trials), Counter()))
              for s in trials[0]["slices"]}
    steps = Counter()
    for t in trials:
        for step, cost in t["calibration_by_step"].items():
            steps[t["domain"] + "." + step] += cost
    if sum(steps.values()) != total["calibration_calls"]:
        raise AssertionError("budget mismatch")
    return dict(**economics(total), windows=windows, slices=slices, calibration_by_step=steps,
                recovery_to_30pct=recovery, learning_ms=round(total["learning_ns"] / 1e6, 3),
                **{name: latency(values) for name, values in timings.items()})


def compare(seeds=FINAL, domains=DOMAINS, **options):
    systems = {}
    for system in SYSTEMS:
        timings = dict(prediction=[], decide=[])
        trials = [trial(system, domain, seed, timings, **options)
                  for domain in domains for seed in seeds]
        summary = summarize(trials, timings)
        records = []
        for t in trials:
            record = dict(domain=t["domain"], seed=t["seed"], **economics(t["counts"]),
                          calibration_by_step=t["calibration_by_step"])
            if system == "r3":
                record["marginal_calls_saved"] = [w["estimates"] for w in t["windows"] if w["window"]]
            records.append(record)
        systems[system] = dict(summary=summary, trials=records)
    reference = systems["agent"]["trials"]
    for result in systems.values():
        for actual, expected in zip(result["trials"], reference, strict=True):
            if actual["total"] != expected["total"] or actual["tasks"] != expected["tasks"]:
                raise AssertionError("unpaired workloads")
    for system in ("cache", "r3_fixed"):
        for fixed, r2 in zip(systems[system]["trials"], systems["r2"]["trials"], strict=True):
            if any(fixed[k] != r2[k] for k in ("calibration_by_step", "verified")):
                raise AssertionError("unequal fixed calibration")
    return dict(seeds=seeds, development_seeds=DEVELOPMENT,
                workload=dict(batch=BATCH, windows_per_revision=options.get("windows", WINDOWS) + 1,
                              samples=Counter(options.get("samples", SAMPLES)), revisions=[1, 2]),
                systems=systems)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", nargs="+", type=int, default=FINAL)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    with args.output.open("x") as out:
        json.dump(compare(args.seeds), out, indent=2)
        out.write("\n")
