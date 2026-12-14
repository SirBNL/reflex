<div align="center">

<a href="https://github.com/SirBNL/reflex/releases/tag/v1.0.0">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/readme-hero-dark.svg" />
  <source media="(prefers-color-scheme: light)" srcset="assets/readme-hero-light.svg" />
  <img src="assets/readme-hero-dark.svg" width="100%" alt="Reflex — Local Python decision runtime for AI agents. Learn categorical routing rules from verified outcomes, audit under budget, and fall back under uncertainty." />
</picture>
</a>

<br />

[**Quick Start**](#quick-start) &nbsp;·&nbsp; [**SDK Example**](#add-a-decision) &nbsp;·&nbsp; [**Architecture**](#how-reflex-works) &nbsp;·&nbsp; [**Benchmarks**](#benchmark-results) &nbsp;·&nbsp; [**CLI**](#cli-reference) &nbsp;·&nbsp; [**فارسی**](README-FA.md)

<br /><br />

<sub>
  <strong>v1.0.0</strong> &nbsp;·&nbsp;
  <strong>CPython 3.12+</strong> &nbsp;·&nbsp;
  <strong>Zero Runtime Dependencies</strong> &nbsp;·&nbsp;
  <strong>SQLite WAL Journal</strong> &nbsp;·&nbsp;
  <a href="LICENSE"><strong>MIT License</strong></a>
</sub>

</div>

---

**Reflex is a local Python SDK for bounded decisions your agent makes repeatedly.** It indexes independently verified outcomes in SQLite, compiles explainable categorical rules over familiar and supported unseen inputs, and audits a budgeted sample of its own predictions. Whenever evidence is missing, contradicted, or an audit cannot run, control returns immediately to your host agent.

Think **support queue routing**, **document parser selection**, or **CI test-suite dispatch**. Reflex returns a categorical label — your application always owns authorization, side effects, and execution.

## Why Reflex

| Design principle | How Reflex Enforces It |
| --- | --- |
| **Shadow-First Adoption** | `Reflex()` defaults to shadow mode: your host agent remains in control while Reflex logs proposals side-by-side against real verified receipts. |
| **Independent Truth Only** | Fallback answers never self-certify as training data. Evidence enters exclusively via authoritative `observe()`, delayed `feedback()`, or a `verify` callback. |
| **Budgeted Self-Auditing** | Eligible predictions are sampled deterministically under an explicit `Audit(seed, interval, budget)` contract. Unavailable verifiers fail safe to fallback. |
| **Instant Quarantine & Recovery** | A single audit dispute retires contradicted paths, quarantines the affected context, and requires fresh agreeing confirmations before local reuse resumes. |
| **Zero-Dependency Local Runtime** | Pure Python 3.12+ backed by SQLite transactions, versioned rollback, canonical JSON export/import, and **65.6 µs** mean SDK routing latency in the synthetic Linux study. |

## Quick Start

Run the offline simulation straight from a repository checkout with **CPython 3.12** — no installation, external packages, or API keys required.

```bash
git clone https://github.com/SirBNL/reflex.git
cd reflex
python -m reflex_decisions demo --plain
```

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/readme-lifecycle-dark.svg" />
  <source media="(prefers-color-scheme: light)" srcset="assets/readme-lifecycle-light.svg" />
  <img src="assets/readme-lifecycle-dark.svg" width="100%" alt="Offline support queue replay across 191 decisions: learned reuse, hidden exception caught at request 91, and policy shift recovered at request 112 with 69.1% net call savings." />
</picture>

> **What you see in the terminal:** Starting from 30 verified bootstrap examples, Reflex serves 80 repeat tickets locally with zero errors. When a hidden exception appears, **Audit #91** detects the mismatch after 7 misses, retires 5 contradicted paths, and resumes `triage` after two confirmations at **#92**. A later unannounced policy shift is caught at **#112** and recovered at **#113** — finishing with **132 / 191 calls saved (69.1%)** and **180 / 191 correct decisions**.

[Full terminal transcript](reports/demo.txt) &nbsp;·&nbsp; [Demo implementation](reflex_decisions/demo.py) &nbsp;·&nbsp; [Offline wheel install](docs/quickstart.md)

## Add a Decision

Wrap your existing agent call as the fallback. Start in **shadow mode** (`Reflex()`) to inspect proposals without changing live behavior, then opt into **adaptive mode** once verified receipts match your policy.

```python
from reflex_decisions import Reflex


def agent():
    return "review"

with Reflex(mode="adaptive") as lab:
    route = lab.register("queue", {"tier": ["free", "pro"]}, ["review", "priority"])
    x = {"tier": "pro"}
    route.observe("receipt-7", x, "priority")
    answer = route.decide(x, agent, verify=lambda: "priority")
    print(answer.source, answer.label)
```

<details>
<summary><strong>More runnable examples — Drift recovery, Structured JSON providers &amp; Shadow mode</strong></summary>

### Shadow-first integration with delayed feedback

```python
from reflex_decisions import Reflex

x = {"channel": "chat"}
with Reflex() as lab:  # defaults to shadow mode
    desk = lab.register("desk", {"channel": ["chat", "email"]}, ["queue", "page"])
    result = desk.decide(x, lambda: "queue")
    assert result.source == "fallback"

    # Submit an authoritative receipt later using the issued ticket
    desk.feedback("receipt-14", result.ticket, "queue")
    print(desk.explain(x))
```

### Budgeted auditing across a live policy shift

See [`examples/workflow.py`](examples/workflow.py) for a full 30-request host tool dispatch loop with `Audit(seed=4, interval=6, budget=40)`, and [`examples/structured.py`](examples/structured.py) / [`examples/openai_compatible.py`](examples/openai_compatible.py) for strict JSON-schema provider adapters.

</details>

## How Reflex Works

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/readme-architecture-dark.svg" />
  <source media="(prefers-color-scheme: light)" srcset="assets/readme-architecture-light.svg" />
  <img src="assets/readme-architecture-dark.svg" width="100%" alt="Verified receipts enter the evidence journal; a proposed label passes an evidence and audit gate or returns to host fallback." />
</picture>

| Stage | Mechanism | Safety Invariant |
| --- | --- | --- |
| **1. Learn** | Indexes verified contexts and compiles 1–3 field pure categorical paths requiring local witnesses and unanimous agreement. | Conflicting or retired paths block generalization; pending evidence never acts as a witness. |
| **2. Audit** | Samples eligible local predictions using a seeded deterministic budget before returning an automatic label. | If an audit is due and the verifier is unavailable or fails, Reflex immediately routes to fallback. |
| **3. Adapt** | Retires contradicted paths, quarantines the disputed input, and waits for fresh independent confirmations. | Unrelated exact verified matches remain available; rollback preserves version history in SQLite. |

[Architecture deep dive](docs/architecture.md) &nbsp;·&nbsp; [Audit & recovery semantics](docs/auditing.md) &nbsp;·&nbsp; [Host integration guide](docs/integrations.md)

## Benchmark Results

**Paired synthetic evaluation** across **9,000 tasks** and **34,018 decisions** spanning coding, support, and document workflows (3 sealed seeds: `85001`, `85009`, `85021`). Every fallback, calibration, and audit call is charged against total cost.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/readme-benchmarks-dark.svg" />
  <source media="(prefers-color-scheme: light)" srcset="assets/readme-benchmarks-light.svg" />
  <img src="assets/readme-benchmarks-dark.svg" width="100%" alt="Net simulated call reduction across 34,018 synthetic decisions: 42.48% for audited Reflex v1 vs 31.96% for repeat-skipping cache." />
</picture>

| System | Raw Coverage | Fallback | Calibration | Audits | Equivalent Calls | Net Saved | Task Success | Unseen Routed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Always-agent | 0% | 34,018 | 0 | 0 | 34,018 | 0.00% | 92.74% | 0% |
| Exact cache | 41.04% | 20,058 | 6,528 | 0 | 26,586 | 21.85% | 95.01% | 0% |
| Frozen R2 | 45.88% | 18,411 | 6,528 | 0 | 24,939 | 26.69% | 95.36% | 13.71% |
| Skip verified repeats | 41.03% | 20,061 | 3,085 | 0 | 23,146 | 31.96% | 95.01% | 0% |
| **Reflex v1 · audited** | 52.58% | 16,132 | 2,299 | 1,135 | 19,566 | **42.48%** | 95.63% | 27.71% |
| Reflex R3 · unaudited | 52.65% | 16,108 | 2,297 | 0 | 18,405 | 45.90% | 95.63% | 28.56% |

> **Cost-sensitivity check:** Turning auditing on traded **3.42 percentage points** of stable-workload savings (1,135 audits, saving 14,452 calls total) for an **88% error reduction** on repeated hidden exceptions. When an audit costs **5×** a fallback call, net savings drop to **29.14%**, where a repeat-skipping cache is cheaper. Real LLM latency, token pricing, and production safety remain unverified.

<details>
<summary><strong>Online drift &amp; stress-test matrix (hidden exceptions, abrupt/gradual shifts &amp; noisy verifiers)</strong></summary>

Each row aggregates 3 sealed online streams. Detection and recovery count exposed contexts that were detected and subsequently achieved three consecutive correct automatic decisions.

| Challenge × Length | R3 Wrong | V1 Wrong / Auto | Detected / Recovered / Exposed | Audits | V1 Net Saved |
| --- | ---: | ---: | ---: | ---: | ---: |
| Repeated hidden × 100 | 300 | 36 / 294 | 3 / 3 / 3 | 20 | 61.33% |
| Abrupt shift × 400 | 900 | 14 / 1,194 | 3 / 3 / 3 | 78 | 85.50% |
| Gradual shift × 400 | 702 | 86 / 1,176 | 12 / 12 / 12 | 91 | 82.92% |
| Rare exception × 400 | 17 | 15 / 1,198 | 1 / 0 / 3 | 72 | 86.33% |
| Noisy verifier × 400 | 900 | 19 / 1,003 | 2 / 2 / 3 | 185 | 60.67% |

**Key honest finding:** Auditing reliably caught repeated hidden exceptions (**300 → 36** wrong) and abrupt/gradual shifts, while rare exceptions (15 wrong decisions versus 17 for R3 over long streams) and noisy verifiers (false alarms) remain fundamental limits of finite sampling.

[Full V1 study report](reports/V1.md) &nbsp;·&nbsp; [Benchmark protocol](docs/benchmarks.md) &nbsp;·&nbsp; [Raw JSON data](reports/V1.json)

</details>

## CLI Reference

Every local journal can be inspected, audited, and explained directly from the terminal via `python -m reflex_decisions` (or `reflex-decisions` after wheel installation).

| Command | Purpose |
| --- | --- |
| `python -m reflex_decisions demo --plain` | Run the offline support-queue replay with hidden exception and policy drift. |
| `python -m reflex_decisions demo --db run.db --plain` | Persist the demo run into a fresh SQLite journal for inspection. |
| `python -m reflex_decisions stats --db run.db` | Print per-decision economics, fallback, audit, and savings counters. |
| `python -m reflex_decisions inspect --db run.db support.route` | List active rules, retired paths, and quarantined contexts. |
| `python -m reflex_decisions explain --db run.db support.route` | Explain why a given categorical input is reused, audited, or routed to fallback. |
| `python -m reflex_decisions audit --db run.db support.route` | Inspect audit history, disputes, quarantine events, and recovery streaks. |
| `python -m reflex_decisions benchmark` | Replay the sealed 9,000-task paired synthetic benchmark suite. |

## When to Use — and When Not to Use

| Good Fit for Reflex | Keep on the Host Agent |
| --- | --- |
| Bounded, reversible choices from a small closed label set | Open-ended generation, nuanced reasoning, or free-form replies |
| High-repeat traffic where skipping the model eliminates a real call | Requests where the same LLM call still has to generate the reply |
| Authoritative, independent verification receipts exist | Irreversible, authorization-critical, or safety-critical actions |
| Modest single-writer local SQLite workloads | High-concurrency distributed multi-writer deployments |

> **Remember:** A finite audit budget offers no finite detection guarantee for rare exceptions, and SQLite evidence files are stored unencrypted. Read the full [limitations](docs/limitations.md) before enabling adaptive routing.

<details>
<summary><strong>Reproduce benchmarks, build offline wheels &amp; verify repository integrity</strong></summary>

```bash
# 1. Verify repository manifest and deterministic checks
python verify.py

# 2. Replay the sealed 9,000-task paired benchmark
python -m reflex_decisions benchmark

# 3. Verify frozen R3/v1 parity and isolated offline wheel install
python -m tools.release_check
```

Local wheel packaging requires `setuptools>=68` and `wheel` installed in your environment. No package is published to PyPI.

</details>

---

<div align="center">

[**MIT License**](LICENSE) &nbsp;·&nbsp; [Changelog](CHANGELOG.md) &nbsp;·&nbsp; [Contributing](CONTRIBUTING.md) &nbsp;·&nbsp; [v1.0.0 Release](https://github.com/SirBNL/reflex/releases/tag/v1.0.0) &nbsp;·&nbsp; [نسخهٔ فارسی](README-FA.md)

</div>
