"""Opt-in R3 categorical learner and SDK. No simulator or task knowledge."""
from dataclasses import asdict, dataclass
from itertools import combinations
import json
from pathlib import Path
from time import perf_counter_ns
from typing import Callable, Iterable

from .adaptive import Activation, Adaptive, Contract, Explanation, Features, Key, Rule, token
from .runtime import Decision, Reflex, Result


@dataclass(frozen=True)
class Limits(Activation):
    # Persist the learner identity in the contract so switching algorithms is cold.
    algorithm: str = "r3"


class Conditional(Adaptive):
    """Reuse verified exact inputs and generalize only with agreeing witnesses."""

    def _exact(self, key: Key) -> Rule | None:
        labels = self.seen.get(key)
        if labels and len(labels) == 1:
            return Rule(tuple(zip(self.names, key)), next(iter(labels)), self.repeats[key])
        return None

    def _witnessed(self, rule: Rule, key: Key) -> bool:
        # A local witness for each free value conditions on the entire branch.
        fixed = dict(rule.when)
        return all(any(row[i] == key[i] for row in self.contexts[rule.when])
                   for i, name in enumerate(self.names) if name not in fixed)

    def predict(self, x: Features) -> Explanation:
        if not self.contract.valid(x):
            return Explanation(None, "schema")
        key = tuple(x[name] for name in self.names)
        if key in self.seen:
            exact = self._exact(key)
            return (Explanation(exact.label, "exact", (exact,)) if exact
                    else Explanation(None, "conflict"))
        prediction = super().predict(x)
        if prediction.label is not None:
            # Also require every pair to have occurred with this *label*.
            for pair in combinations(zip(self.names, key), 2):
                if prediction.label not in self.counts.get(pair, ()):
                    return Explanation(None, "novel_pair")
        return prediction


class StopCalibration(Exception):
    """No label available. Do not invent an action for dependent steps."""


@dataclass
class Costs:
    calibration_calls: int = 0
    learning_ns: int = 0
    selection_ns: int = 0
    automatic: int = 0
    fallback: int = 0
    decide_ns: int = 0


class Route(Decision):
    def __init__(self, lab, name, contract, limits):
        super().__init__(lab, name, contract, limits)
        self.costs = Costs()
        self._reset_sampling()

    def _reset_sampling(self) -> None:
        self._initial_calls = self._batch_start = self.costs.calibration_calls
        self._hits = 0
        self._gain = self.marginal_calls_saved = None

    def _replace(self, model: Adaptive, operation: str) -> None:
        super()._replace(model, operation)
        self._reset_sampling()

    def begin_batch(self, remaining: int) -> None:
        """Forecast calls saved by one more label from calibration traffic alone."""
        if type(remaining) is not int or remaining < 0:
            raise ValueError("expected nonnegative forecast")
        spent = self.costs.calibration_calls
        prior = self._batch_start - self._initial_calls
        calls = spent - self._batch_start
        # Smooth the observed pre-query hit rate. Approximate the local gain
        # by a line from cold start to the midpoint of the last batch.
        if prior and (calls or self._hits):
            hit_rate = (self._hits + 1) / (self._hits + calls + 2)
            self._gain = hit_rate / (prior + calls / 2)
        self.marginal_calls_saved = None if self._gain is None else remaining * self._gain
        if not remaining:
            self.marginal_calls_saved = 0.0
        self._hits = 0
        self._batch_start = spent

    def calibrate(self, x: Features, request: Callable[[], str]) -> tuple[str, bool]:
        """Return label and whether purchased. Only verified purchases may be observed."""
        if self.lab.mode != "adaptive":
            raise ValueError("selective calibration requires adaptive mode")
        start = perf_counter_ns()
        proposal = self.explain(x)
        self.costs.selection_ns += perf_counter_ns() - start
        if proposal.label is not None:
            self._hits += 1
            return proposal.label, False
        value = self.marginal_calls_saved
        if proposal.reason in ("conflict", "schema", "stale") or (value is not None and value < 1):
            raise StopCalibration
        self.costs.calibration_calls += 1
        label = request()
        if token(label) not in self.contract.labels:
            raise ValueError("requested label outside contract")
        return label, True

    def observe(self, event_id: str, x: Features, label: str) -> None:
        start = perf_counter_ns()
        super().observe(event_id, x, label)
        self.costs.learning_ns += perf_counter_ns() - start

    def decide(self, x: Features, fallback: Callable[[], str]) -> Result:
        start = perf_counter_ns()
        result = super().decide(x, fallback)
        self.costs.decide_ns += perf_counter_ns() - start
        self.costs.automatic += result.automatic
        self.costs.fallback += not result.automatic
        return result

    def economics(self) -> dict:
        """Cumulative counts and local timings for this handle, including fallback time."""
        c = self.costs
        total = c.automatic + c.fallback
        return dict(**asdict(c), net_calls_saved=c.automatic - c.calibration_calls,
                    fallback_rate=c.fallback / total if total else None,
                    marginal_calls_saved=self.marginal_calls_saved)

    def _build(self, events: list) -> Conditional:
        model = Conditional(self.contract, self.limits)
        if type(events) is not list:
            raise ValueError("expected event list")
        for record in events:
            if type(record) is not list or len(record) != 3 or not model.add(*record):
                raise ValueError("invalid or duplicate event")
        return model


class ReflexV3(Reflex):
    def __init__(self, path: str | Path = ":memory:", *, mode: str = "shadow",
                 support: int = 4, minimum: int = 12):
        super().__init__(path, mode=mode, support=support, minimum=minimum)

    def register(self, name: str, schema: dict, labels: Iterable[str], *,
                 revision: str) -> Route:
        contract = Contract.create(schema, labels, revision)
        return Route(self, token(name), contract,
                     Limits(self.limits.support, self.limits.minimum, self.limits.depth))

    def open(self, name: str) -> Route:
        row = self.db.execute("SELECT contract FROM versions WHERE name=? ORDER BY id DESC LIMIT 1",
                              (name,)).fetchone()
        if not row:
            raise ValueError("unknown decision")
        spec = json.loads(row[0])
        if spec["activation"].get("algorithm") != "r3":
            raise ValueError("expected R3 contract")
        contract = Contract.create(dict(spec["schema"]), spec["labels"], spec["revision"])
        return Route(self, name, contract, Limits(**spec["activation"]))
