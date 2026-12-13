![Reflex — Teach your agent when it can skip the model.](assets/reflex.svg)

![v1.0.0, tested on CPython 3.12, zero runtime dependencies](assets/status.svg)

Reflex learns local routing rules from independently verified decisions, checks a sample of confident answers and calls your agent when evidence runs short.

For a support queue, an exact cache can remember a ticket. Reflex can also recognize a new combination of account type, priority and region. It returns a label. Your application controls every action.

**[Quickstart](docs/quickstart.md) · [Auditing](docs/auditing.md) · [Benchmarks](reports/V1.md) · [Integrations](docs/integrations.md) · [Release notes](RELEASE.md)**

## Watch a rule break

Run from the checkout with CPython 3.12. The demo needs no installation, credentials or network.

```sh
python -m reflex_decisions demo --plain
```

![Terminal replay showing a hidden exception, two local corrections and eleven incorrect decisions](assets/demo.svg)

[Plain transcript](reports/demo.txt) · [Simulator source](reflex_decisions/demo.py)

The simulator hides a policy exception and then changes the policy without warning. The audits arrive **after seven mistakes and four more after the change**. The exceptionally repetitive workload makes this a demonstration of the mechanism. Use the paired study below to compare systems.

## Add a decision

Before integration, the host calls `agent()` on every request. Wrap that same callback as the fallback. This [tested example](examples/minimal.py) opts into adaptive mode and uses a simulated external receipt and verifier.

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

The example prints `automatic priority`. Start an integration with `Reflex()` in **shadow mode**. It always calls the host and exposes the proposal for comparison. A model answer alone never teaches Reflex. Supply independently checked receipts through `observe` or delayed `feedback`.

## How it works

```mermaid
flowchart LR
    Host[Host application] --> SDK[Schema and revision]
    SDK --> Rules[Exact evidence and categorical paths]
    Rules --> Gate{Evidence and audit gate}
    Gate -->|eligible| Label[Return label]
    Gate -->|abstain| Agent[Host fallback]
    Agent --> Label
    Gate -->|sample or expiry| Check[Independent verifier]
    Check --> Store[(SQLite journal)]
    Host -->|verified feedback| Store
    Store --> Rules
```

Each supported path must agree with the others. Distinct verified inputs supply evidence for generalization. A seeded audit lottery gives extra weight to unseen combinations, aging evidence and recent errors. Periodic checks also cover exact repeats. A due check that cannot run sends the request to fallback.

```mermaid
stateDiagram-v2
    [*] --> Learning
    Learning --> Eligible : sufficient verified evidence
    Eligible --> Quarantine : verified disagreement
    Quarantine --> Quarantine : conflicting receipt resets streak
    Quarantine --> Eligible : fresh confirmations
    Eligible --> Learning : explicit revision
```

A counterexample retires contradicted paths and quarantines the disputed input. Unrelated exact matches stay available. Rebuilding a broader path requires fresh, distinct witnesses. See [architecture](docs/architecture.md) and [audit semantics](docs/auditing.md).

## What did the checks cost?

**Synthetic study** · 9,000 tasks · 34,018 decisions · three held-out seeds · coding, support and document workflows.

![Bar chart comparing simulated net call reduction across caches, R2, R3 and v1](assets/savings.svg)

| System | Automatic | Calibration | Audits | Fallback | Net saved | Task success |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Always-agent | 0 | 0 | 0 | 34,018 | 0% | 92.74% |
| Exact cache | 13,960 | 6,528 | 0 | 20,058 | 21.85% | 95.01% |
| Cache skipping verified repeats | 13,957 | 3,085 | 0 | 20,061 | 31.96% | 95.01% |
| Frozen R2 | 15,607 | 6,528 | 0 | 18,411 | 26.69% | 95.36% |
| Frozen R3 | 17,910 | 2,297 | 0 | 16,108 | 45.90% | 95.63% |
| V1 audits off | 17,910 | 2,297 | 0 | 16,108 | 45.90% | 95.63% |
| **V1 audited** | **17,886** | **2,299** | **1,135** | **16,132** | **42.48%** | **95.63%** |

Net reduction is one minus total fallback, calibration and audit calls divided by all scored decisions. At five calls per audit, v1 falls to **29.14%**. The study observed zero wrong automatic answers on the sealed workflows. This gives no guarantee for a new policy.

In a separate **online** test, frozen R3 missed the same hidden exception 300 times in 300 requests. Audited v1 missed it 36 times. Infrequent exceptions often escaped detection entirely. [Full results](reports/V1.md) include short runs, false alarms, latency and the common unseen-input probe. [Protocol](docs/benchmarks.md) · [Raw JSON](reports/V1.json)

## Where it fits

Use Reflex for bounded, reversible choices with repeat traffic and trustworthy receipts, such as selecting a queue, a document parser or a test suite. Measure whether the model call actually disappears. If the same generation still writes a reply, count **zero** skipped calls for that routing shortcut.

Avoid open-ended generation, sparse one-off traffic, irreversible or safety-critical decisions, and cases where the host cannot independently verify outcomes. A finite audit budget can miss a rare error indefinitely. Read the [limitations](docs/limitations.md) before enabling adaptive execution.

## Install and reproduce

Use a clean source checkout for verification. Run the install command from a separate source copy if you want to keep build products outside the strict inventory. Offline builds need local setuptools and wheel.

```sh
python verify.py
python -m reflex_decisions benchmark
python -m pip install --no-index --no-build-isolation .
reflex-decisions demo --non-interactive
```

The local distribution name is `sirbnl-reflex-decisions`. The source is licensed under [MIT](LICENSE). No PyPI package has been published. [Development and CI](CONTRIBUTING.md) · [Migration](docs/quickstart.md) · [Changelog](CHANGELOG.md) · [Frozen R2](reports/R2.md) · [Frozen R3](reports/R3.md)
