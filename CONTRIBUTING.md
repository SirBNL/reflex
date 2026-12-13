# Contributing to Reflex

Read [AGENTS.md](AGENTS.md) and [the architecture](docs/architecture.md). Work offline on CPython 3.12. Keep provider code, domain policies and model scores outside the serving policy. A useful change starts with a failing receipt trace or a clear integration need.

```sh
python -m unittest tests.test_recovery tests.test_sdk
python verify.py
python -m tools.release_check
```

The last command includes verification, both R3 and v1 benchmark replays and a wheel installation in a temporary environment. Use Linux with local setuptools and wheel available. The [quickstart](docs/quickstart.md) shows the equivalent isolated installation. Hosted CI provisions build tools before the offline checks.

Keep build output, databases and result experiments outside the inventory. List new reviewed files in the explicit v1 set in `verify.py`. The original checks, hashes and references must remain intact. Generate demo assets with `python -m tools.render`. Inspect the SVGs and compare the transcript. Regenerate the README hero, demo replay and benchmark card with `python -m tools.render_readme`. The hero uses CSS inside its SVG and respects reduced-motion preferences. Do not update stored results without a reviewed protocol and fresh final seeds.

Include reproduction steps, seed choices, label provenance, failures, abstentions, budget effects and remaining counterexamples in reviews. The [benchmark protocol](docs/benchmarks.md) specifies score isolation. Never send live traffic or commit credentials.
