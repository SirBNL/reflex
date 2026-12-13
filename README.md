# Reflex v0.3

An offline Python SDK for learning repeated categorical decisions from verified
examples. Reflex returns labels. Your application supplies a fallback and decides
how to use the result. Shadow mode is the default.

## Quick start

Run from the checkout with CPython 3.12. All commands use the standard library.
No install, credentials, network or external tools are needed.

```sh
python -m reflex_lab demo
python -m reflex_lab inspect
python -m reflex_lab explain
python -m reflex_lab stats
python -m reflex_lab benchmark
python verify.py
```

The demo uses a simulated web workspace on Linux. Watch npm selection become
automatic, fall back on a new policy and recover with pnpm. The demo writes
`.private/reflex-demo.sqlite3`. Repeated runs append history and counters.
Use `python -m reflex_lab --db PATH demo` to choose another demo file. Use a
dedicated database because the demo registers two policies for `coding.packages`.

```sh
python -m reflex_lab inspect coding.packages --all
python -m reflex_lab explain coding.packages '{"stack":"web","lock":"missing","workspace":"yes","os":"mac","region":"west"}'
python -m reflex_lab benchmark --seeds 101 103 107 --output /tmp/reflex-run.json
```

Choose a new file for each JSON run. The benchmark includes cold starts,
calibration, held-out tasks and a policy change in three simulated environments.
Read [the R2 findings](reports/R2.md) and [machine-readable results](reports/R2.json)
before interpreting the numbers. All calls and token estimates are simulated.

## R3 selective calibration

Run `python -m reflex_lab.compare --output /tmp/reflex-r3.json` with an unused
path for the paired [R3 experiment](reports/R3.md). The original benchmark and
`from reflex_lab import Reflex` still use R2.

For R3 use `from reflex_lab.r3 import ReflexV3, StopCalibration` and a dedicated
database. Registration, verified observations and routing follow the example
below. In adaptive mode, call `route.begin_batch(remaining)` with the expected
number of future decisions before each separate calibration batch.
`label, purchased = route.calibrate(x, request)` calls the zero-argument
supplier only when buying evidence. Observe only purchased, independently
verified results. On `StopCalibration`, skip the unresolved calibration item
and any dependent steps. Use `decide` for serving. `route.economics()` tracks
costs for the lifetime of that handle. Reopening restores verified evidence
and starts fresh sampling estimates and cost counters.

## Minimal integration

```python
from reflex_lab import Reflex

with Reflex(mode="adaptive", minimum=4, support=2) as lab:
    route = lab.register("desk", {"topic": ["invoice", "login"]},
                         ["billing", "accounts"], revision="policy-1")
    x = {"topic": "invoice"}
    # Four independently checked historical tickets, each with a unique ID.
    for event, topic, desk in [("t1", "invoice", "billing"), ("t2", "login", "accounts"),
                               ("t3", "invoice", "billing"), ("t4", "login", "accounts")]:
        route.observe(event, {"topic": topic}, desk)
    result = route.decide(x, fallback=lambda: "billing")
    print(result.label, result.automatic, result.explanation.reason)
    # billing True exact
```

The example opts into adaptive mode and lowers the thresholds for a tiny domain.
Supply an SQLite path as the first argument to `Reflex` to persist state.
`lab.open("desk")` reopens the latest contract and thresholds. Register a **new
revision** when policy changes. Old handles abstain. A schema, label set or
activation change on registration also starts a fresh epoch.

| Mode | Evaluate rules | Call fallback |
| --- | --- | --- |
| `observe` | No | Always |
| `shadow` | Yes | Always |
| `adaptive` | Yes | On abstention |

Every mode learns **only** through explicit `observe`. Supply independently
verified evidence. Never feed an unverified fallback or prediction back as truth.
Malformed features cause abstention. Invalid training events and out-of-contract
fallback labels raise `ValueError`. Fallback exceptions propagate.

- `route.explain(x)` returns a proposal, reason and matching conditions without routing.
- `route.inspect()`, `route.history()`, `route.version` and `lab.stats()` expose state.
- `route.export_rules()` returns JSON with rules **and training events**. Keep it
  private. `route.import_rules(text)` replaces the current evidence after validation.
  Use only trusted sources. `route.rollback(version)` appends a restoration within
  the current epoch. Both operations can restore old mistakes.
- [Architecture and limits](docs/architecture.md) describes the inference guards,
  persistence model, simulator and evaluation boundary.

## Frozen experiment

`python verify.py` checks the pinned original manifest, runs the test suite,
compares all 60 R0 rows and reruns the original Guarded grade. The historical
`development_gate: false` is expected. Its exception task has 83 incorrect
suggestions among 308. R2 is evaluated separately.

[Original results](reports/bench.json) · [Guarded grade](reports/baseline.json) ·
[راهنمای فارسی نسخهٔ پیشین](docs/PLAN.fa.md) · [Closed R1 task](docs/R1.md) ·
[Working agreement](AGENTS.md)
