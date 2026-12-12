"""Single-owner SQLite SDK for offline label decisions."""
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import sqlite3
from typing import Callable, Iterable, Self

from .adaptive import Activation, Adaptive, Contract, Explanation, Features, token


def encode(value: object) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


@dataclass(frozen=True)
class Result:
    label: str
    automatic: bool
    explanation: Explanation


class Reflex:
    def __init__(self, path: str | Path = ":memory:", *, mode: str = "shadow",
                 support: int = 4, minimum: int = 16, depth: int = 3):
        if mode not in ("observe", "shadow", "adaptive"):
            raise ValueError("unknown mode")
        self.mode = mode
        self.limits = Activation(support, minimum, depth)
        self.db = sqlite3.connect(path)
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS versions (
                id INTEGER PRIMARY KEY, name TEXT NOT NULL, epoch INTEGER NOT NULL,
                contract TEXT NOT NULL, operation TEXT NOT NULL, payload TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS history ON versions(name, id);
            CREATE TABLE IF NOT EXISTS counters (
                name TEXT, reason TEXT, automatic INTEGER, count INTEGER,
                PRIMARY KEY(name,reason,automatic));
        """)

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc: object) -> None:
        self.db.close()

    def register(self, name: str, schema: dict, labels: Iterable[str], *,
                 revision: str) -> "Decision":
        contract = Contract.create(schema, labels, revision)
        return Decision(self, token(name), contract, self.limits)

    def stats(self) -> dict:
        data = {}
        for name, reason, auto, count in self.db.execute(
                "SELECT name,reason,automatic,count FROM counters ORDER BY name,reason"):
            row = data.setdefault(name, dict(total=0, automatic=0, fallback=0, reasons={}))
            row["total"] += count
            row["automatic" if auto else "fallback"] += count
            row["reasons"][reason] = row["reasons"].get(reason, 0) + count
        return data

    def names(self) -> list[str]:
        return [r[0] for r in self.db.execute("SELECT DISTINCT name FROM versions ORDER BY name")]

    def open(self, name: str) -> "Decision":
        row = self.db.execute("SELECT contract FROM versions WHERE name=? ORDER BY id DESC LIMIT 1",
                              (name,)).fetchone()
        if not row:
            raise ValueError("unknown decision")
        spec = json.loads(row[0])
        contract = Contract.create(dict(spec["schema"]), spec["labels"], spec["revision"])
        return Decision(self, name, contract, Activation(**spec["activation"]))


class Decision:
    def __init__(self, lab: Reflex, name: str, contract: Contract, limits: Activation):
        self.lab, self.name, self.contract = lab, name, contract
        self.limits = limits
        self._spec = encode(dict(**asdict(contract), activation=asdict(limits)))
        head = self._head()
        self.version, self.epoch, spec = head or (0, 0, None)
        if spec != self._spec:
            self.epoch += 1
            self._append("register", [])
        self._model = self._restore(self.version)

    def _head(self) -> tuple | None:
        return self.lab.db.execute(
            "SELECT id,epoch,contract FROM versions WHERE name=? ORDER BY id DESC LIMIT 1",
            (self.name,)).fetchone()

    def _current(self) -> bool:
        return self._head() == (self.version, self.epoch, self._spec)

    def _append(self, operation: str, data: list) -> None:
        db = self.lab.db
        with db:
            db.execute("BEGIN IMMEDIATE")
            if (self._head() or (0,))[0] != self.version:
                raise ValueError("stale handle")
            cursor = db.execute(
                "INSERT INTO versions(name,epoch,contract,operation,payload) VALUES(?,?,?,?,?)",
                (self.name, self.epoch, self._spec, operation, encode(data)))
        self.version = cursor.lastrowid

    def _build(self, events: list) -> Adaptive:
        model = Adaptive(self.contract, self.limits)
        if type(events) is not list:
            raise ValueError("expected event list")
        for record in events:
            if type(record) is not list or len(record) != 3 or not model.add(*record):
                raise ValueError("invalid or duplicate event")
        return model

    def _restore(self, version: int) -> Adaptive:
        events = []
        last = None
        for last, op, payload in self.lab.db.execute(
                "SELECT id,operation,payload FROM versions "
                "WHERE name=? AND epoch=? AND id<=? ORDER BY id", (self.name, self.epoch, version)):
            if op != "observe":
                events.clear()
            events.extend(json.loads(payload))
        if last != version:
            raise ValueError("unknown version in current epoch")
        return self._build(events)

    def observe(self, event_id: str, x: Features, label: str) -> None:
        """Supply a separately verified observation. Never called by decide()."""
        if not self._current():
            raise ValueError("stale handle")
        if self._model.add(event_id, x, label):
            try:
                self._append("observe", [[event_id, x, label]])
            except Exception:
                self._model = self._restore(self.version)
                raise

    def explain(self, x: Features) -> Explanation:
        if not self._current():
            return Explanation(None, "stale")
        return self._model.predict(x)

    def decide(self, x: Features, fallback: Callable[[], str]) -> Result:
        prediction = (Explanation(None, "observe") if self.lab.mode == "observe"
                      else self.explain(x))
        auto = self.lab.mode == "adaptive" and prediction.label is not None
        label = prediction.label if auto else fallback()
        if token(label) not in self.contract.labels:
            raise ValueError("fallback outside contract")
        with self.lab.db:
            self.lab.db.execute(
                "INSERT INTO counters VALUES(?,?,?,1) ON CONFLICT(name,reason,automatic) "
                "DO UPDATE SET count=count+1", (self.name, prediction.reason, int(auto)))
        return Result(label, auto, prediction)

    def history(self) -> list[tuple[int, str]]:
        return self.lab.db.execute(
            "SELECT id,operation FROM versions WHERE name=? AND epoch=? ORDER BY id",
            (self.name, self.epoch)).fetchall()

    @staticmethod
    def _events(model: Adaptive) -> list:
        return [[event, dict(zip(model.names, key)), label]
                for event, (key, label) in model.events.items()]

    def _replace(self, model: Adaptive, operation: str) -> None:
        self._append(operation, self._events(model))
        self._model = model

    def rollback(self, version: int) -> None:
        if type(version) is not int:
            raise ValueError("expected integer version")
        self._replace(self._restore(version), f"rollback {version}")

    def inspect(self) -> dict:
        if not self._current():
            raise ValueError("stale handle")
        return dict(name=self.name, version=self.version, epoch=self.epoch,
                    revision=self.contract.revision, activation=asdict(self.limits),
                    observations=len(self._model.events), contexts=len(self._model.seen),
                    conflicts=sum(len(v) > 1 for v in self._model.seen.values()),
                    rules=[asdict(r) for r in self._model.rules()])

    def _bundle(self, model: Adaptive) -> dict:
        return dict(format=1, name=self.name, contract=asdict(self.contract),
                    activation=asdict(model.limits), events=self._events(model),
                    rules=[asdict(rule) for rule in model.rules()])

    def export_rules(self) -> str:
        if not self._current():
            raise ValueError("stale handle")
        return encode(self._bundle(self._model))

    def import_rules(self, document: str) -> None:
        """Trusted evidence only. Recompile and compare instead of executing data."""
        bundle = json.loads(document)
        if type(bundle) is not dict or "events" not in bundle:
            raise ValueError("expected rule bundle")
        model = self._build(bundle["events"])
        if encode(bundle) != encode(self._bundle(model)):
            raise ValueError("incompatible or inconsistent rules")
        self._replace(model, "import")
