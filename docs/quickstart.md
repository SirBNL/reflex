# Quickstart and migration

From the repository root, `python -m reflex_decisions demo` runs directly on CPython 3.12. To install locally, use a build environment with setuptools 68 or newer and wheel already present. The following commands build from a disposable copy so the verification inventory stays clean.

```sh
tmp=$(mktemp -d)
mkdir "$tmp/src"
cp -R pyproject.toml README.md reflex_decisions reflex_lab "$tmp/src/"
python -m pip wheel --no-deps --no-index --no-build-isolation -w "$tmp" "$tmp/src"
python -m venv "$tmp/env"
"$tmp/env/bin/python" -m pip install --no-index --no-deps "$tmp"/*.whl
"$tmp/env/bin/reflex-decisions" demo --plain
```

The Python module is `reflex_decisions`. The console script is `reflex-decisions`. This is a local release candidate. Name availability has not been checked.

## Shadow first

```python
from reflex_decisions import Reflex

x = {"channel": "chat"}
with Reflex() as lab:
    desk = lab.register("desk", {"channel": ["chat", "email"]}, ["queue", "page"])
    result = desk.decide(x, lambda: "queue")
    assert result.source == "fallback"
    desk.feedback("receipt-14", result.ticket, "queue")  # independent outcome
    print(desk.explain(x))
```

Use a stable event ID from an authoritative source. New verified observations may also arrive through `desk.observe(event_id, x, label)`. `calibrate(x, request, verify=...)` is an adaptive-only selective purchase. When its source is calibration, independently validate the response before submitting feedback. A verified audit has already settled that ticket. An automatic return is never a receipt.

## Reopen and inspect

```sh
tmp=$(mktemp -d)
python -m reflex_decisions demo --db "$tmp/run.db" --plain
python -m reflex_decisions stats --db "$tmp/run.db"
python -m reflex_decisions inspect --db "$tmp/run.db" support.route
python -m reflex_decisions explain --db "$tmp/run.db" support.route
python -m reflex_decisions audit --db "$tmp/run.db" support.route
```

The demo refuses to overwrite an existing file. Its headline includes 30 separately purchased bootstrap labels that the SDK receives as external observations. The stored SDK counters include only callbacks made by the SDK itself.

In application code, pass a database path to `Reflex(path, mode="adaptive")` and call `lab.open("desk")` to reuse the stored policy. Save `version = desk.version` before changes. Use `desk.rollback(version)` within the current epoch, or transfer `desk.export_state()` to `desk.import_state(document)` on a matching registration. Rollback never refunds spent calls. Reopen other handles after a write. `desk.history()` explains audit and rule transitions, `inspect()` returns rule candidates and quarantine state, and `stats(audit_cost=5)` prices attempts at five fallback equivalents.

## Compatibility

The `reflex_lab` module, CLI, legacy SQLite tables, R2 API and opt-in `reflex_lab.r3.ReflexV3` are unchanged. V1 uses its own table and journal format. There is no automatic conversion from a legacy export. Start a separate database and replay original trusted receipts with unique IDs. Audit settings are part of registration. Bump `revision` when policy changes are known. Compare shadow proposals with fresh independent outcomes before opting into adaptive decisions.

V1 raises on unknown serving inputs or stale handles. The host can explicitly send those cases to its own safe fallback. V1 `calibrate` returns a `Result` and does not implement the historical R3 batch forecast or `StopCalibration`. Its stats count completed non-calibration decisions, plus all fallback, audit and paid training attempts, even callback failures that were successfully journaled.
