"""Pure categorical policy. No I/O, providers or task-specific assumptions."""
from collections import Counter, defaultdict, deque
from dataclasses import dataclass
from hashlib import blake2b

from reflex_lab.adaptive import Activation, Cell, Contract, Explanation, Features, Key, token
from reflex_lab.r3 import Conditional


@dataclass(frozen=True)
class Audit:
    """Per decision and revision. Budget counts attempts per fixed request window."""

    budget: int = 20
    window: int = 100
    rate: float = .02
    interval: int = 20
    max_age: int = 500
    confirmations: int = 2
    seed: int = 0
    enabled: bool = True

    def __post_init__(self):
        if type(self.enabled) is not bool or type(self.seed) is not int:
            raise ValueError("expected boolean enabled and integer seed")
        if type(self.rate) not in (int, float) or not 0 <= self.rate <= 1:
            raise ValueError("rate must be in [0, 1]")
        if any(type(n) is not int or n < 1 for n in
               (self.window, self.interval, self.max_age, self.confirmations)):
            raise ValueError("positive integer limits required")
        if self.confirmations < 2:
            raise ValueError("recovery requires at least two confirmations")
        if type(self.budget) is not int or not 0 <= self.budget <= self.window:
            raise ValueError("budget must be between zero and window")


@dataclass(frozen=True)
class Plan:
    proposal: Explanation
    due: str | None = None


class Evidence:
    """Latest confirmed context values plus a reversible quarantine.

    Pure paths lose eligibility immediately when a contrary receipt arrives.
    Rebuild the small derived index on conflict only, never on a prediction.
    """

    def __init__(self, contract: Contract, limits: Activation, audit: Audit):
        self.contract, self.limits, self.audit = contract, limits, audit
        self.model = Conditional(contract, limits)
        self.confirmed: dict[Key, str] = {}
        self.pending: dict[Key, tuple[str, int]] = {}
        self.last: dict[Key, int] = {}
        self.at: dict[Cell, int] = {}
        self.hits = Counter()
        self.errors = defaultdict(lambda: deque(maxlen=8))
        self.retired: dict[Cell, tuple[str, int]] = {}
        self.log: list[dict] = []
        self.tick = self.sequence = self.observations = 0

    def key(self, x: Features) -> Key:
        return tuple(x[n] for n in self.model.names)

    def fields(self, key: Key) -> Features:
        return dict(zip(self.model.names, key))

    def blocked(self, cell: Cell) -> bool:
        # Removing a disputed witness can make a formerly impure path look pure.
        return cell in self.retired or any(
            all(self.fields(key)[k] == v for k, v in cell) for key in self.pending)

    def predict(self, x: Features) -> Explanation:
        if not self.contract.valid(x):
            return Explanation(None, "schema")
        if self.key(x) in self.pending:
            return Explanation(None, "quarantine")
        prediction = self.model.predict(x)
        if prediction.reason != "exact" and any(
                self.blocked(rule.when) for rule in prediction.rules):
            return Explanation(None, "retired")
        return prediction

    def plan(self, x: Features, mode: str, name: str) -> Plan:
        p = self.predict(x)
        a = self.audit
        if mode == "shadow" or not a.enabled:
            return Plan(p)
        if p.reason == "quarantine":
            return Plan(p, "recovery")
        if p.label is None:
            return Plan(p)
        if self.hits[self.key(x)] + 1 >= a.interval:
            return Plan(p, "periodic")
        age = self.tick + 1 - max(self.at.get(r.when, 0) for r in p.rules)
        if age >= a.max_age:
            return Plan(p, "expired")
        # Higher risk on generalizations, aging evidence and recent local misses.
        misses = max(sum(self.errors.get(r.when, ())) for r in p.rules)
        risk = (2 if p.reason != "exact" else 1) + age / a.max_age + misses
        source = f"{a.seed}/{name}/{self.tick + 1}".encode()
        draw = int.from_bytes(blake2b(source, digest_size=8).digest()) / 2**64
        return Plan(p, "sample" if draw < min(1., a.rate * risk) else None)

    def note(self, event: str, key: Key, **data) -> None:
        self.log.append(dict(at=self.tick, event=event, features=self.fields(key), **data))

    def _index(self, key: Key, label: str) -> None:
        # Exactly one witness per full input, even after many confirmations.
        self.model.add(str(len(self.model.events)), self.fields(key), label)

    def _rebuild(self) -> None:
        self.model = Conditional(self.contract, self.limits)
        for key, label in self.confirmed.items():
            self._index(key, label)

    def accept(self, x: Features, label: str, sequence: int, tick: int) -> None:
        """Sequence is the original decision order, never delivery order."""
        if not self.contract.valid(x) or token(label) not in self.contract.labels:
            raise ValueError("feedback outside contract")
        key = self.key(x)
        if sequence <= self.last.get(key, 0):
            self.note("late", key, reason="newer verified outcome already applied")
            return
        self.last[key] = sequence
        self.observations += 1
        self.hits[key] = 0
        exact = tuple(sorted(x.items()))
        cells = set(self.model._cells(x)) | {exact}
        previous = self.predict(x)
        was_pending = key in self.pending
        mismatch = previous.label is not None and previous.label != label
        for cell in sorted(cells):
            self.at[cell] = max(tick, self.at.get(cell, 0))
            branch = self.model._rule(cell)
            expected = self.confirmed.get(key) if cell == exact else branch.label if branch else None
            if expected is not None:
                self.errors[cell].append(int(expected != label))
                if expected != label and cell != exact and cell not in self.retired:
                    self.retired[cell] = expected, max(self.sequence, sequence)
                    self.note("retired", key, rule=cell, expected=expected, received=label,
                              reason="verified counterexample to a supported path")
        if mismatch or was_pending:
            prior, count = self.pending.get(key, (None, 0))
            count = count + 1 if prior == label else 1
            if not was_pending:
                self.note("quarantined", key, expected=previous.label, received=label,
                          reason="verified disagreement", rule=exact)
                if key in self.confirmed:
                    del self.confirmed[key]
                    self._rebuild()
            elif prior != label:
                self.note("restart", key, received=label, reason="inconsistent recovery labels")
            if count < self.audit.confirmations:
                self.pending[key] = label, count
                return
            del self.pending[key]
            self.note("revalidated", key, label=label, confirmations=count,
                      reason="consecutive fresh verified outcomes")
        if key not in self.confirmed:
            self.confirmed[key] = label
            self._index(key, label)

        # A retired path can return only on distinct post-alarm evidence.
        for cell in sorted(cells & self.retired.keys()):
            prior, cutoff = self.retired[cell]
            path = self.model._rule(cell)
            if path and sum(self.last[k] > cutoff for k in self.model.contexts[cell]) >= self.limits.support:
                del self.retired[cell]
                self.note("path_revalidated", key, rule=cell, prior=prior, label=path.label,
                          reason="pure path with fresh distinct witnesses")
