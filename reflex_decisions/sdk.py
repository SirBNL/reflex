"""Small single-owner SDK with an append-only SQLite journal."""
import asyncio
from collections import Counter
from contextlib import contextmanager
from dataclasses import asdict
import json
import logging
from pathlib import Path
import sqlite3
from threading import RLock
from time import perf_counter_ns
from typing import Callable, Iterable, Self
from uuid import uuid4

from reflex_lab.adaptive import Activation, Contract, Explanation, Features, token
from reflex_lab.runtime import encode

from .journal import Journal, Result, can_return
from .policy import Audit

log = logging.getLogger(__name__)
Verifier = Callable[[], str | None]
Fallback = Callable[[], str]


class StaleHandle(ValueError):
    """The registered decision changed. Reopen it before retrying."""


class Reflex:
    """One local runtime per database. Use as a context manager."""

    def __init__(self, path: str | Path = ":memory:", *, mode: str = "shadow",
                 audit: Audit = Audit(), support: int = 4, minimum: int = 12):
        if mode not in ("shadow", "adaptive") or not isinstance(audit, Audit):
            raise ValueError("expected shadow or adaptive mode and an Audit policy")
        self.mode, self.audit, self.limits = mode, audit, Activation(support, minimum)
        self.persistence_ns = 0
        self._lock, self._busy = RLock(), False
        self._db = sqlite3.connect(path, check_same_thread=False)
        try:
            self._db.executescript("""
                CREATE TABLE IF NOT EXISTS decisions_v1(
                    id INTEGER PRIMARY KEY, name TEXT NOT NULL, epoch INTEGER NOT NULL,
                    spec TEXT NOT NULL, operation TEXT NOT NULL, payload TEXT NOT NULL,
                    totals TEXT NOT NULL);
                CREATE INDEX IF NOT EXISTS head_v1 ON decisions_v1(name,id);
            """)
        except Exception:
            self.close()
            raise

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    @contextmanager
    def _guard(self):
        with self._lock:
            if self._busy:
                raise RuntimeError("callbacks cannot re-enter this runtime")
            self._busy = True
            try:
                yield
            finally:
                self._busy = False

    def close(self) -> None:
        with self._guard():
            self._db.close()

    def register(self, name: str, schema: dict, labels: Iterable[str], *,
                 revision: str = "1") -> "Decision":
        """Changing schema, revision or policy starts a cold epoch."""
        with self._guard():
            contract = Contract.create(schema, labels, revision)
            return Decision(self, token(name), contract, self.limits, self.audit)

    def open(self, name: str) -> "Decision":
        """Resume the saved schema and policy, using this runtime's mode."""
        with self._guard():
            row = self._db.execute("SELECT spec FROM decisions_v1 WHERE name=? "
                                   "ORDER BY id DESC LIMIT 1", (token(name),)).fetchone()
            if not row:
                raise ValueError("unknown decision")
            spec = json.loads(row[0])
            c = spec["contract"]
            contract = Contract.create(dict(c["schema"]), c["labels"], c["revision"])
            return Decision(self, name, contract, Activation(**spec["limits"]),
                            Audit(**spec["audit"]), existing=True)

    def stats(self) -> dict:
        with self._guard():
            names = [r[0] for r in self._db.execute("SELECT DISTINCT name FROM decisions_v1")]
        return {name: self.open(name).stats() for name in sorted(names)}


class Decision:
    """Registered categorical decision. All external work belongs to the caller."""

    def __init__(self, lab, name, contract, limits, audit, existing=False):
        self.lab, self.name, self.contract = lab, name, contract
        self.limits, self.audit = limits, audit
        self._spec = encode(dict(contract=asdict(contract), limits=asdict(limits),
                                 audit=asdict(audit)))
        head = self._head()
        self.version, self.epoch, spec, totals = head or (0, 0, None, "{}")
        self._totals = Counter(json.loads(totals))
        self._state = self._empty()
        if self._spec != spec:
            if existing:
                raise StaleHandle("registration changed")
            self.epoch += 1
            self._totals.clear()
            self._append("register", [])
        else:
            self._state = self._restore(self.version)

    def _empty(self):
        return Journal(self.contract, self.limits, self.audit)

    def _head(self):
        return self.lab._db.execute(
            "SELECT id,epoch,spec,totals FROM decisions_v1 WHERE name=? ORDER BY id DESC LIMIT 1",
            (self.name,)).fetchone()

    def _check(self):
        if self._head()[0] != self.version:
            raise StaleHandle("stale handle, reopen this decision")

    def _restore(self, version: int) -> Journal:
        state = self._empty()
        last = None
        for last, op, payload in self.lab._db.execute(
                "SELECT id,operation,payload FROM decisions_v1 "
                "WHERE name=? AND epoch=? AND id<=? ORDER BY id",
                (self.name, self.epoch, version)):
            if op != "append":
                state = self._empty()
                state.replay(json.loads(payload), self.name)
            else:
                state.replay([json.loads(payload)], self.name)
        if last != version:
            raise ValueError("unknown version in this epoch")
        return state

    def _append(self, op, payload, delta=None):
        start = perf_counter_ns()
        db = self.lab._db
        totals = self._totals.copy()
        if delta:
            if delta["adaptive"] and totals["adaptive"] % self.audit.window == 0:
                totals["used"] = 0
            totals["used"] += delta["audits"]
            totals.update(delta)
        try:
            with db:
                db.execute("BEGIN IMMEDIATE")
                if (self._head() or (0,))[0] != self.version:
                    raise StaleHandle("concurrent change")
                cursor = db.execute("INSERT INTO decisions_v1(name,epoch,spec,operation,payload,"
                                    "totals) VALUES (?,?,?,?,?,?)",
                                    (self.name, self.epoch, self._spec, op, encode(payload),
                                     encode(totals)))
        except BaseException:
            if self.version and op == "append":
                self._state = self._restore(self.version)
            raise
        self.version, self._totals = cursor.lastrowid, totals
        self.lab.persistence_ns += perf_counter_ns() - start

    def _learn(self, record: list) -> bool:
        with self.lab._guard():
            self._check()
            if not self._state.learn(record):
                return False
            self._append("append", record)
            return True

    def observe(self, event_id: str, x: Features, label: str) -> bool:
        """Attest a new externally verified example, ordered by ingestion."""
        if not self.contract.valid(x):
            raise ValueError("invalid features")
        return self._learn(["observe", event_id, x.copy(), label])

    def feedback(self, event_id: str, ticket: str, label: str) -> bool:
        """Attest one delayed outcome for a decision ticket. Retries are idempotent."""
        return self._learn(["feedback", event_id, ticket, label])

    def explain(self, x: Features) -> Explanation:
        """Read-only proposal before audit selection."""
        with self.lab._guard():
            self._check()
            return self._state.predict(x)

    def calibrate(self, x: Features, request: Fallback, *, verify: Verifier | None = None) -> Result:
        """Selectively buy a training label. Validate purchases before observe()."""
        if self.lab.mode != "adaptive":
            raise ValueError("calibration requires adaptive mode")
        return self._run(x, request, verify, "calibrate", True)

    def decide(self, x: Features, fallback: Fallback, *, verify: Verifier | None = None,
               learn: bool = True) -> Result:
        """Return a label. Only a separate verifier or explicit receipt can teach."""
        return self._run(x, fallback, verify, self.lab.mode, learn)

    async def adecide(self, x: Features, fallback: Fallback, *,
                      verify: Verifier | None = None, learn: bool = True) -> Result:
        """Run synchronous callbacks on a worker thread without blocking the loop."""
        return await asyncio.to_thread(self.decide, x, fallback, verify=verify, learn=learn)

    def _label(self, label):
        if token(label) not in self.contract.labels:
            raise ValueError("callback returned a label outside the contract")
        return label

    def _run(self, x, fallback, verify, mode, learn):
        if type(learn) is not bool or not callable(fallback) or (
                verify is not None and not callable(verify)):
            raise ValueError("invalid routing options")
        with self.lab._guard():
            self._check()
            if not self.contract.valid(x):
                raise ValueError("features outside contract")
            x = x.copy()
            plan = self._state.plan(x, mode, self.name)
            status, checked, ticket, failed = "skip", None, uuid4().hex, True
            try:
                if plan.due:
                    used = self._totals["used"] if self._totals["adaptive"] % self.audit.window else 0
                    if used >= self.audit.budget:
                        status = "exhausted"
                    elif verify is None:
                        status = "missing"
                    else:
                        status = "error"
                        try:
                            answer = verify()
                        except (TimeoutError, ConnectionError):
                            answer = None
                        if answer is None:
                            status = "unavailable"
                        else:
                            checked = self._label(answer)
                            status = "verified"
                auto = can_return(plan, mode, checked)
                label = plan.proposal.label if auto else self._label(fallback())
                failed = False
            finally:
                record = ["request", x, mode, ticket, status, checked, learn, failed]
                delta = self._state.request(record, plan)
                self._append("append", record, delta)
            if plan.due:
                log.info("%s audit %s (%s)", self.name, plan.due, status)
            source = "automatic" if auto else "calibration" if mode == "calibrate" else "fallback"
            return Result(label, auto, plan.proposal, ticket if learn else None, source,
                          status if plan.due else None)

    def stats(self, *, audit_cost: float = 1.) -> dict:
        """Simulated calls at a supplied per-audit price. Observations are external."""
        if type(audit_cost) not in (int, float) or not 0 <= audit_cost < float("inf"):
            raise ValueError("expected nonnegative finite cost")
        with self.lab._guard():
            self._check()
            c = self._totals
            calls = c["fallback"] + c["calibration"] + audit_cost * c["audits"]
            return {**{k: c[k] for k in ("total", "automatic", "fallback", "calibration",
                                         "audits", "exhausted", "unavailable", "failures")},
                    "alarms": sum(e["event"] == "quarantined" for e in self._state.log),
                    "calls": calls, "net_saved": c["total"] - calls}

    def history(self) -> list[dict]:
        """Return a detached audit and rule transition log."""
        with self.lab._guard():
            self._check()
            return json.loads(encode(self._state.log))

    def inspect(self) -> dict:
        with self.lab._guard():
            self._check()
            s = self._state
            return dict(name=self.name, version=self.version, epoch=self.epoch,
                        **json.loads(self._spec), observations=s.observations,
                        rules=self._rules(s), quarantined=[
                            dict(features=s.fields(k), candidate=v, streak=n)
                            for k, (v, n) in s.pending.items()],
                        retired=[dict(when=cell, label=v[0]) for cell, v in s.retired.items()])

    @staticmethod
    def _rules(state):
        return [dict(**asdict(r), recent_errors=list(state.errors.get(r.when, ())),
                     last_verified=state.at.get(r.when)) for r in state.model.rules()
                if len(r.when) == len(state.model.names) or not state.blocked(r.when)]

    def _bundle(self, state):
        return dict(format=1, name=self.name, spec=json.loads(self._spec),
                    records=state.records, rules=self._rules(state))

    def export_state(self) -> str:
        with self.lab._guard():
            self._check()
            return encode(self._bundle(self._state))

    def _replace(self, state, operation):
        state.invalidate()
        self._append(operation, state.records)
        self._state = state

    def import_state(self, document: str) -> None:
        """Recompile a trusted JSON export before atomic replacement."""
        with self.lab._guard():
            self._check()
            state = self._empty()
            try:
                bundle = json.loads(document)
                state.replay(bundle["records"], self.name)
                if encode(bundle) != encode(self._bundle(state)):
                    raise ValueError("incompatible bundle")
            except (TypeError, KeyError, ValueError, RecursionError) as exc:
                raise ValueError("invalid Reflex state") from exc
            self._replace(state, "import")

    def rollback(self, version: int) -> None:
        """Restore evidence within this epoch. Spent calls are never refunded."""
        if type(version) is not int or not 0 < version <= self.version:
            raise ValueError("expected a known version")
        with self.lab._guard():
            self._check()
            self._replace(self._restore(version), f"rollback {version}")
