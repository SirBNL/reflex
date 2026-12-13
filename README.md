<div align="center">

<a href="https://github.com/SirBNL/reflex/releases/tag/v1.0.0">
  <img src="assets/readme-hero.svg" width="100%" alt="Reflex — Teach your agent when it can skip the model" />
</a>

[**Run the demo**](#quick-start) &nbsp;·&nbsp; [**How it works**](#how-it-works) &nbsp;·&nbsp; [**Results**](#benchmark) &nbsp;·&nbsp; [**Release**](https://github.com/SirBNL/reflex/releases/tag/v1.0.0) &nbsp;·&nbsp; [**فارسی**](README-FA.md)

</div>

**Reflex is a local Python SDK for decisions your agent makes repeatedly.** It learns routing rules from independently verified outcomes, reuses them on familiar and supported new inputs, and samples its own predictions for audit. When evidence runs short, the host agent takes over.

Think support queue selection, document parser routing, or choosing a test suite. Reflex returns a label. Your application decides how to act on it.

## Quick start

From a checkout with **CPython 3.12**, run the offline demo. No install or API key needed.

```bash
python -m reflex_decisions demo --plain
```

<img src="assets/readme-demo.svg" width="100%" alt="Offline support queue replay. A route learned as accounts is corrected to triage, then returns to accounts after a policy change." />

The support queue starts with verified examples. A hidden exception produces seven wrong decisions before an audit catches it at request 91. A later policy change produces four more before the next correction. After two agreeing confirmations, Reflex can reuse the new label again.

[Full terminal transcript](reports/demo.txt) &nbsp;·&nbsp; [Demo source](reflex_decisions/demo.py)

## Add a decision

Use your existing agent function as the fallback. This [tested example](examples/minimal.py) opts into adaptive mode and supplies a simulated verified receipt.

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

This prints `automatic priority`. For a new integration, start with **`Reflex()`**. Shadow mode calls the host and exposes the proposed label for comparison. Supply independent receipts through `observe` or delayed `feedback`. The fallback's answer alone never becomes evidence.

## How it works

| Step | What Reflex does |
| --- | --- |
| **Learn** | Indexes verified examples and builds explainable rules over bounded categorical inputs. Conflicting rules trigger fallback. |
| **Audit** | Checks some eligible predictions with an independent verifier under a configurable budget. A due audit that cannot run sends the request to fallback. |
| **Adapt** | Retires contradicted rules, quarantines the disputed input, and waits for fresh confirmations. Unrelated exact matches stay available. |

```mermaid
flowchart TD
    A["Verified outcomes"] --> B["SQLite evidence journal"]
    B --> C["Propose a label"]
    C --> D{"Evidence and audit gate"}
    D -->|Eligible| E["Return learned label"]
    D -->|Uncertain| F["Host fallback"]
    D -->|Audit due| G{"Independent check"}
    G -->|Confirmed| E
    G -->|Disagrees| H["Quarantine disputed input"]
    H --> B
    H --> F
    G -->|Unavailable| F
```

[Architecture](docs/architecture.md) &nbsp;·&nbsp; [Audit semantics](docs/auditing.md) &nbsp;·&nbsp; [Host integration](docs/integrations.md)

## Benchmark

**Synthetic evaluation** across 9,000 tasks and 34,018 decisions in coding, support, and document workflows. All fallback, calibration, and audit calls count in the total.

<img src="assets/readme-results.svg" width="100%" alt="Net simulated call reduction vs always calling the agent: 31.96% for cache with repeat skipping, 45.90% for R3, and 42.48% for audited v1." />

| What did auditing buy? | Result |
| --- | --- |
| **42.48%** fewer simulated calls | Audited v1 saved 14,452 calls after charging 1,135 audits and 2,299 calibration calls. |
| **300 → 36** wrong decisions | In the separate online challenge, auditing cut repeated hidden-exception errors by 88% relative to R3. |
| **29.14%** savings at a higher audit price | When an audit costs five simulated calls, the repeat-skipping cache is cheaper. |

Rare exceptions can still escape detection. These results establish a trade-off on synthetic traffic. Real LLM savings and production safety remain unverified.

[Full results](reports/V1.md) &nbsp;·&nbsp; [Protocol](docs/benchmarks.md) &nbsp;·&nbsp; [Raw data](reports/V1.json)

## Use it where a call can actually disappear

- Choose a bounded, reversible action from a small set of labels.
- Look for repeat traffic and a source of independent verification.
- Count zero calls saved whenever the same model request still has to generate a reply.
- Keep open-ended, irreversible, and safety-critical decisions on the host. A finite audit budget can miss a rare error indefinitely.

[Limitations](docs/limitations.md) &nbsp;·&nbsp; [Quickstart and install](docs/quickstart.md)

<details>
<summary><strong>Reproduce the results and verify the build</strong></summary>

```bash
python verify.py
python -m reflex_decisions benchmark
python -m tools.release_check
```

The release check replays the frozen R3 and v1 benchmarks and verifies an offline wheel install. It requires local setuptools and wheel. No package is published to PyPI.

</details>

---

<div align="center">

[**MIT License**](LICENSE) &nbsp;·&nbsp; [Changelog](CHANGELOG.md) &nbsp;·&nbsp; [Contributing](CONTRIBUTING.md) &nbsp;·&nbsp; [Latest release](https://github.com/SirBNL/reflex/releases/latest)

</div>
