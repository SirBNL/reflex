"""Paired synthetic evaluation. See docs/benchmarks.md for the two protocols."""
from collections import Counter
from dataclasses import asdict
from itertools import product
from random import Random
from time import perf_counter_ns

from reflex_lab import compare, evaluate
from reflex_lab.r3 import ReflexV3
from reflex_lab.runtime import Reflex as R2
from reflex_lab.sim import DOMAINS
from reflex_lab.sim.core import Session, run

from . import Audit, Reflex

DEV = (41011, 41017)
FINAL = (85001, 85009, 85021)
SYSTEMS = ("agent", "cache", "cache_unique", "r2", "r3", "v1_off", "v1")
CASES = ("hidden", "rare", "abrupt", "gradual", "noisy_delayed", "noisy_stable")


def runtime(system, seed):
    if system.startswith("v1"):
        return Reflex(mode="adaptive", audit=Audit(seed=seed, enabled=system == "v1"))
    return (ReflexV3 if system == "r3" else R2)(mode="adaptive")


def economics(c):
    base = evaluate.metrics(c)
    calls = c["calls"] + c["calibration_calls"] + c["audits"]
    n, saved = c["total"], c["automatic"] - c["audits"]
    return dict(**base, audits=c["audits"], training_audits=c["training_audits"], equivalent=calls, net=1 - calls / n,
                net_5x=1 - (calls + 4 * c["audits"]) / n,
                break_even=c["calibration_calls"] * n / saved if saved > 0 else None,
                learning_ms=c["learning_ns"] / 1e6,
                persistence_ms=c["persistence_ns"] / 1e6 if "persistence_ns" in c else None)


class Sealed(evaluate.Policy):
    """No scored feedback. A separate deterministic provider can veto on audit."""

    def __init__(self, domain, revision, lab, times):
        super().__init__("reflex", domain, revision, lab)
        self.domain, self.rev, self.times = domain, revision, times
        self.audits = 0

    def audit(self, step, x):
        self.audits += 1
        return self.domain.agent(step, x, self.rev)

    def predict(self, step, x):
        route = self.models[step]
        start = perf_counter_ns()
        result = route.decide(x, lambda: route.contract.labels[0],
                              verify=lambda: self.audit(step, x), learn=False)
        self.times.append(perf_counter_ns() - start)
        return result.label if result.automatic else None

    def train(self, base, window, seen):
        counts = Counter()

        def select(step, x, fallback):
            r = self.models[step].calibrate(x, fallback, verify=lambda: self.audit(step, x))
            selected.append(r)
            return r.label

        for i in range((window - 1) * evaluate.BATCH, window * evaluate.BATCH):
            selected = []
            session = Session(self.domain, self.rev, "train", Random(base + i), select)
            self.domain.workflow(session)
            assert session.calls == sum(not r.automatic for r in selected)
            counts["calibration_calls"] += session.calls
            for r, (step, x, label, ok) in zip(selected, session.receipts, strict=True):
                if r.audit == "verified":
                    # Already supplied one independent observation for this ticket.
                    seen.add(evaluate.key(step, x))
                    counts["training_audits"] += 1
                elif not r.automatic and ok:
                    self.models[step].feedback(str(i), r.ticket, label)
                    seen.add(evaluate.key(step, x))
                    counts["verified"] += 1
        return counts


def workflow(system, domain, seed, times, windows=evaluate.WINDOWS, samples=evaluate.SAMPLES):
    if not system.startswith("v1"):
        return compare.trial(system, domain, seed, times, windows=windows, samples=samples)["counts"]
    total = Counter()
    with runtime(system, seed) as lab:
        for rev in (1, 2):
            start = perf_counter_ns()
            policy = Sealed(domain, rev, lab, times["decide"])
            total["learning_ns"] += perf_counter_ns() - start
            base = seed * 1_000_000 + rev * 100_000
            counts, seen = Counter(), set()
            for window in range(windows + 1):
                if window:
                    start = perf_counter_ns()
                    counts.update(policy.train(base, window, seen))
                    counts["learning_ns"] += perf_counter_ns() - start
                for i, sample in enumerate(samples):
                    counts.update(evaluate.score(policy, domain, rev,
                                  base + 10000 + window * len(samples) + i, sample, seen, []))
            counts["audits"] = policy.audits
            ledger = sum((Counter(r.stats()) for r in policy.models.values()), Counter())
            assert (ledger["total"], ledger["fallback"], ledger["calibration"], ledger["audits"]) == (
                counts["total"], counts["calls"], counts["calibration_calls"], counts["audits"])
            total.update(counts)
        total["persistence_ns"] = lab.persistence_ns
    return total


def common_probe(domain, seed):
    """Fixed calibration, same public always-agent trace and identical unseen denominator."""
    scores = {s: Counter() for s in SYSTEMS}
    for rev in (1, 2):
        base = seed * 1_000_000 + rev * 100_000
        seen, train, probe = set(), [], []
        for i in range(evaluate.BATCH * evaluate.WINDOWS):
            session = run(domain, rev, "train", base + i, lambda step, x, f: f())
            for step, x, label, ok in session.receipts:
                if ok:
                    train.append((step, str(i), x, label))
                    seen.add(evaluate.key(step, x))
        for i, sample in enumerate(evaluate.SAMPLES):
            session = run(domain, rev, sample, base + 90000 + i, lambda step, x, f: f())
            probe.extend((step, x) for step, x, _, _ in session.receipts
                         if evaluate.key(step, x) not in seen)
        for system in SYSTEMS:
            with runtime(system, seed) as lab:
                kind = {"agent": "agent", "cache": "cache", "cache_unique": "cache"}
                policy = evaluate.Policy(kind.get(system, "reflex"), domain, rev, lab)
                for record in train:
                    policy.learn(*record)
                for step, x in probe:
                    label = policy.predict(step, x)
                    c = scores[system]
                    c["n"] += 1
                    c["auto"] += label is not None
                    c["wrong"] += label is not None and not domain.check(step, x, rev, label)
    return scores


def features(bits):
    return dict(zip("abcde", bits, strict=True))


def stream(case, seed, horizon):
    """Precompute traffic and noise independently of routing and verification."""
    rng = Random(seed)
    affected = ["10000", "10001", "10010", "10011"]
    for i in range(horizon):
        if case in ("hidden", "rare"):
            bits = "11110" if case == "hidden" or rng.random() < .01 else "00000"
            changed = bits == "11110"
        else:
            j = rng.randrange(4) if case == "gradual" else 0
            bits = affected[j]
            changed = case != "noisy_stable" and i >= horizon // 4 + j * horizon // 8
        truth = "R" if changed or bits[0] == "0" else "L"
        noisy = case.startswith("noisy")
        incorrect = rng.random() < .10 and noisy
        receipt = ("L" if truth == "R" else "R") if incorrect else truth
        yield bits, truth, changed, receipt, rng.randint(1, 7) if noisy else 0


def stress(system, case, seed, horizon):
    """Independent post-proposal audits. Oracle fallback is charged and never teaches."""
    traffic = list(stream(case, seed, horizon))
    counts = Counter(total=horizon, tasks=horizon)
    alarms, pending, visits = [], [], {}
    cache, latencies = {}, []
    with runtime(system, seed) as lab:
        route = lab.register("choice", {n: ("0", "1") for n in "abcde"}, ("L", "R"),
                             revision="1")
        start = perf_counter_ns()
        if system != "agent":
            for bits in map("".join, product("01", repeat=5)):
                if not bits.startswith("1111"):
                    label = "L" if bits[0] == "1" else "R"
                    counts["calibration_calls"] += 1
                    counts["verified"] += 1
                    if system.startswith("cache"):
                        cache[bits] = label
                    else:
                        route.observe(bits, features(bits), label)
        counts["learning_ns"] = perf_counter_ns() - start

        def deliver(now):
            for due, origin, ticket in list(pending):
                if due <= now:
                    pending.remove((due, origin, ticket))
                    before = route.stats()["alarms"]
                    start = perf_counter_ns()
                    route.feedback(str(origin), ticket, traffic[origin][3])
                    counts["learning_ns"] += perf_counter_ns() - start
                    if route.stats()["alarms"] > before:
                        alarms.append((now, origin))

        for i, (bits, truth, changed, receipt, delay) in enumerate(traffic):
            x = features(bits)

            def verify():
                counts["audits"] += 1
                return None if delay else receipt

            if system.startswith("v1"):
                deliver(i)
                before = route.stats()["alarms"]
                start = perf_counter_ns()
                result = route.decide(x, lambda: truth, verify=verify)
                latencies.append(perf_counter_ns() - start)
                if route.stats()["alarms"] > before:
                    alarms.append((i, i))
                if result.audit == "unavailable":
                    pending.append((i + delay, i, result.ticket))
                auto, label = result.automatic, result.label
            elif system in ("r2", "r3"):
                start = perf_counter_ns()
                result = route.decide(x, lambda: truth)
                latencies.append(perf_counter_ns() - start)
                auto, label = result.automatic, result.label
            else:
                auto, label = bits in cache, cache.get(bits, truth)
            counts["automatic"] += auto
            counts["wrong"] += auto and label != truth
            counts["calls"] += not auto
            counts["successes"] += label == truth
            if changed:
                visits.setdefault(bits, []).append((i, auto and label == truth, label != truth))
        if system.startswith("v1"):
            counts["persistence_ns"] = lab.persistence_ns
            assert counts["audits"] == route.stats()["audits"]
            assert counts["calls"] == route.stats()["fallback"]
    true_alarms = [(now, origin) for now, origin in alarms
                   if traffic[origin][2] and traffic[origin][1] == traffic[origin][3]]
    details = []
    for bits, rows in visits.items():
        first = rows[0][0]
        detected = next((now for now, origin in true_alarms if traffic[origin][0] == bits), None)
        recovered = next((r[0] for j, r in enumerate(rows) if detected is not None
                          and r[0] >= detected and len(rows[j:j + 3]) == 3
                          and all(v[1] for v in rows[j:j + 3])), None)
        details.append(dict(key=bits, exposures=len(rows),
                            detection=None if detected is None else detected - first,
                            recovery=None if recovered is None else recovered - first,
                            wrong_before=sum(w for t, _, w in rows if recovered is None or t < recovered)))
    return dict(system=system, case=case, seed=seed, horizon=horizon, changes=details,
                false_alarms=len(alarms) - len(true_alarms), pending=len(pending),
                sdk=compare.latency(latencies), **economics(counts))


def benchmark(seeds=FINAL, domains=DOMAINS):
    if not seeds or len(set(seeds)) != len(seeds):
        raise ValueError("provide distinct seeds")
    results = {}
    probes = {(d.name, s): common_probe(d, s) for d in domains for s in seeds}
    for system in SYSTEMS:
        total, common, rows = Counter(), Counter(), []
        by_domain = {d.name: Counter() for d in domains}
        by_seed = {seed: Counter() for seed in seeds}
        times = dict(prediction=[], decide=[])
        for domain in domains:
            for seed in seeds:
                counts = workflow(system, domain, seed, times)
                total.update(counts)
                by_domain[domain.name].update(counts)
                by_seed[seed].update(counts)
                probe = probes[domain.name, seed][system]
                common.update(probe)
                rows.append(dict(domain=domain.name, seed=seed, common=probe, **economics(counts)))
        results[system] = dict(summary=economics(total), trials=rows, common=common,
                               domains={k: economics(c) for k, c in by_domain.items()},
                               seeds={k: economics(c) for k, c in by_seed.items()},
                               sdk=compare.latency(times["decide"]),
                               prediction=compare.latency(times["prediction"]))
        for row, ref in zip(rows, results["agent"]["trials"], strict=True):
            assert all(row[k] == ref[k] for k in ("seed", "domain", "total", "tasks"))
            assert row["common"]["n"] == ref["common"]["n"]
    online = [stress(system, case, seed, h) for case in CASES for seed in seeds
              for h in ((100,) if case == "hidden" else (40, 400)) for system in SYSTEMS]
    return dict(seeds=seeds, development=DEV, final=FINAL, policy_defaults=asdict(Audit()),
                workflows=results, online=online)
