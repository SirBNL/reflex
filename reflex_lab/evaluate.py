"""Chronological calibration batches and sealed scoring windows."""
from collections import Counter
import math
from pathlib import Path
from statistics import mean
from time import perf_counter_ns

from .guard import Guarded
from .runtime import Reflex
from .sim import DOMAINS
from .sim.core import Domain, Features, run

SYSTEMS = ("agent", "cache", "guarded", "reflex")
SEEDS = (101, 103, 107)
BATCH = 24
WINDOWS = 4
SAMPLES = ("temporal",) * 60 + ("shift",) * 25 + ("adversarial",) * 15


def key(step: str, x: Features) -> tuple:
    return step, tuple(sorted(x.items()))


class Policy:
    """One algorithm and one revision. Only learn() accepts verified labels."""

    def __init__(self, system: str, domain: Domain, revision: int, lab: Reflex):
        self.system, self.revision = system, str(revision)
        self.models = {}
        self.cache = {}
        for step, spec in domain.steps.items():
            if system == "guarded":
                self.models[step] = Guarded(spec.schema, spec.labels, revision=self.revision)
            elif system == "reflex":
                self.models[step] = lab.register(f"{domain.name}.{step}", spec.schema,
                                                 spec.labels, revision=self.revision)

    def learn(self, step: str, event: str, x: Features, label: str) -> None:
        if self.system == "cache":
            self.cache[key(step, x)] = label
        elif self.system == "guarded":
            self.models[step].teach(event, x, label, revision=self.revision)
        elif self.system == "reflex":
            self.models[step].observe(event, x, label)

    def predict(self, step: str, x: Features) -> str | None:
        if self.system == "reflex":
            return self.models[step].explain(x).label
        if self.system == "guarded":
            return self.models[step].predict(x, revision=self.revision).label
        if self.system == "cache":
            return self.cache.get(key(step, x))
        return None


def calibrate(policy: Policy, domain: Domain, rev: int, seed: int, start: int,
              seen: set, batch: int) -> Counter:
    counts = Counter()
    for i in range(start, start + batch):
        session = run(domain, rev, "train", seed + i, lambda step, x, fallback: fallback())
        counts["calibration_calls"] += session.calls
        for step, x, result, accepted in session.receipts:
            if accepted:
                seen.add(key(step, x))
                counts["verified"] += 1
                begin = perf_counter_ns()
                policy.learn(step, str(i), x, result)
                counts["learn_ns"] += perf_counter_ns() - begin
    return counts


def score(policy: Policy, domain: Domain, rev: int, seed: int, sample: str,
          seen: set, latencies: list[int]) -> Counter:
    flags = []

    def route(step, x, fallback):
        start = perf_counter_ns()
        label = policy.predict(step, x)
        latencies.append(perf_counter_ns() - start)
        flags.append(label is not None)
        return label if label is not None else fallback()

    session = run(domain, rev, sample, seed, route)
    counts = Counter(tasks=1, successes=int(session.success), calls=session.calls,
                     tool_failures=int(session.failed), retries_ok=int(session.recovered))
    for auto, (step, x, _, good) in zip(flags, session.receipts, strict=True):
        counts["total"] += 1
        counts["automatic"] += auto
        counts["wrong"] += auto and not good
        if key(step, x) not in seen:
            counts["unseen"] += 1
            counts["unseen_auto"] += auto
            counts["unseen_wrong"] += auto and not good
    return counts


def metrics(c: Counter) -> dict:
    def rate(a, b):
        return round(c[a] / c[b], 6) if c[b] else None

    return {**{k: c[k] for k in ("tasks", "successes", "total", "automatic", "wrong", "calls",
                                  "unseen", "unseen_auto", "unseen_wrong", "tool_failures",
                                  "retries_ok", "calibration_calls", "verified")},
            "coverage": rate("automatic", "total"), "conditional_error": rate("wrong", "automatic"),
            "success": rate("successes", "tasks"), "fallback": rate("calls", "total"),
            "unseen_coverage": rate("unseen_auto", "unseen"),
            "unseen_error": rate("unseen_wrong", "unseen_auto")}


def trial(system: str, domain: Domain, seed: int, latencies: list[int],
          path: str | Path = ":memory:", *, windows: int = WINDOWS,
          batch: int = BATCH, samples: tuple = SAMPLES) -> dict:
    windows_data, slices = [], {s: Counter() for s in dict.fromkeys(samples)}
    total = Counter()
    with Reflex(path, mode="adaptive") as lab:
        for rev in (1, 2):
            start = perf_counter_ns()
            policy = Policy(system, domain, rev, lab)
            total["learn_ns"] += perf_counter_ns() - start
            seen = set()
            base = seed * 1_000_000 + rev * 100_000
            for window in range(windows + 1):
                counts = Counter()
                if window:
                    counts.update(calibrate(policy, domain, rev, base, (window - 1) * batch,
                                            seen, batch))
                # Test seeds and receipts are never passed to learn().
                for i, sample in enumerate(samples):
                    c = score(policy, domain, rev, base + 10000 + window * len(samples) + i,
                              sample, seen, latencies)
                    slices[sample].update(c)
                    counts.update(c)
                windows_data.append(dict(revision=rev, calibration_tasks=window * batch,
                                         **metrics(counts)))
                total.update(counts)
    return dict(seed=seed, domain=domain.name, counts=total, windows=windows_data,
                slices=slices)


def summarize(trials: list[dict], latency: list[int], system: str) -> dict:
    c = sum((t["counts"] for t in trials), Counter())
    windows = []
    for group in zip(*(t["windows"] for t in trials), strict=True):
        counts = Counter()
        for row in group:
            counts.update({k: v for k, v in row.items() if type(v) is int})
        windows.append(dict(revision=group[0]["revision"],
                            calibration_tasks=group[0]["calibration_tasks"], **metrics(counts)))
    slices = {s: metrics(sum((t["slices"][s] for t in trials), Counter()))
              for s in trials[0]["slices"]}
    # Illustrative fixed-price/latency scenario, deliberately separate from local measurements.
    avoided = c["automatic"]
    extra_calls = c["calibration_calls"] if system != "agent" else 0
    net_ns = avoided * 200_000_000 - sum(latency)
    break_even = math.ceil(c["learn_ns"] * c["total"] / net_ns) if net_ns > 0 else None
    standalone_cost = c["learn_ns"] + extra_calls * 200_000_000
    standalone_break_even = math.ceil(standalone_cost * c["total"] / net_ns) if net_ns > 0 else None
    recovery = next((w["calibration_tasks"] for w in windows
                     if w["revision"] == 2 and w["coverage"] >= .30), None)
    return dict(**metrics(c), windows=windows, slices=slices,
                recovery_tasks_to_30pct=recovery,
                reduction_including_calibration=round(avoided / (c["total"] + c["calibration_calls"]), 6),
                standalone_reduction=round((avoided - extra_calls) / c["total"], 6),
                measured=dict(learning_ms=round(c["learn_ns"] / 1e6, 3),
                              mean_prediction_us=round(mean(latency) / 1000, 3),
                              p95_prediction_us=round(sorted(latency)[math.ceil(.95 * len(latency)) - 1]
                                                      / 1000, 3)),
                simulated=dict(avoided_calls=avoided, avoided_tokens=500 * avoided,
                               avoided_usd=round(avoided * .001, 4),
                               break_even_decisions=break_even,
                               standalone_break_even_decisions=standalone_break_even))


def benchmark(seeds: tuple = SEEDS, domains: tuple = DOMAINS, **options) -> dict:
    results = {}
    for system in SYSTEMS:
        latency = []
        trials = [trial(system, domain, seed, latency, **options)
                  for domain in domains for seed in seeds]
        results[system] = dict(summary=summarize(trials, latency, system),
                               trials=[dict(domain=t["domain"], seed=t["seed"], counts=t["counts"])
                                       for t in trials])
    return dict(seeds=seeds, simulated_assumptions=dict(ms_per_call=200, tokens_per_call=500,
                                                        usd_per_million_tokens=2), systems=results)
