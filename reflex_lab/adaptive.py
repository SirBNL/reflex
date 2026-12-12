"""Incremental, bounded categorical rule induction. No executable expressions."""
from collections import Counter
from dataclasses import dataclass
from itertools import combinations
from typing import Iterable

Features = dict[str, str]
Key = tuple[str, ...]
Cell = tuple[tuple[str, str], ...]


def token(value: str) -> str:
    if type(value) is not str or not value.strip() or len(value) > 256:
        raise ValueError("expected a nonempty string of at most 256 characters")
    return value


def vocabulary(values: Iterable[str]) -> tuple[str, ...]:
    if not isinstance(values, (list, tuple, set, frozenset)) or not 1 <= len(values) <= 64:
        raise ValueError("expected 1 to 64 categorical values")
    return tuple(sorted({token(v) for v in values}))


@dataclass(frozen=True)
class Contract:
    schema: tuple[tuple[str, tuple[str, ...]], ...]
    labels: tuple[str, ...]
    revision: str

    @classmethod
    def create(cls, schema: dict, labels: Iterable[str], revision: str) -> "Contract":
        if type(schema) is not dict or not 1 <= len(schema) <= 8:
            raise ValueError("expected 1 to 8 categorical fields")
        fields = tuple(sorted((token(k), vocabulary(v)) for k, v in schema.items()))
        return cls(fields, vocabulary(labels), token(revision))

    def valid(self, x: Features) -> bool:
        return (type(x) is dict and len(x) == len(self.schema)
                and all(type(x.get(k)) is str and x[k] in values for k, values in self.schema))


@dataclass(frozen=True)
class Activation:
    support: int = 4
    minimum: int = 16
    depth: int = 3

    def __post_init__(self) -> None:
        if any(type(n) is not int or n < 1 for n in (self.support, self.minimum, self.depth)):
            raise ValueError("positive integer limits required")
        if self.depth > 4:
            raise ValueError("maximum depth is four")


@dataclass(frozen=True)
class Rule:
    when: Cell
    label: str
    support: int


@dataclass(frozen=True)
class Explanation:
    label: str | None
    reason: str
    rules: tuple[Rule, ...] = ()


class Adaptive:
    """A version space of local paths, indexed by conjunction.

    Support counts distinct complete contexts. Contradictions contaminate every
    matching path. Adding an example never silently drops contrary evidence.
    """

    def __init__(self, contract: Contract, limits: Activation):
        self.contract, self.limits = contract, limits
        self.names = tuple(k for k, _ in contract.schema)
        self.paths = [cols for size in range(1, limits.depth + 1)
                      for cols in combinations(self.names, size)]
        self.events: dict[str, tuple[Key, str]] = {}
        self.seen: dict[Key, set[str]] = {}
        self.counts: dict[Cell, Counter[str]] = {}
        self.contexts: dict[Cell, set[Key]] = {}
        self.repeats: Counter[Key] = Counter()

    def _cells(self, x: Features) -> Iterable[Cell]:
        for cols in self.paths:
            yield tuple((name, x[name]) for name in cols)

    def add(self, event: str, x: Features, label: str) -> bool:
        if not self.contract.valid(x) or token(label) not in self.contract.labels:
            raise ValueError("evidence outside contract")
        key = tuple(x[name] for name in self.names)
        if token(event) in self.events:
            if self.events[event] != (key, label):
                raise ValueError("conflicting event id")
            return False
        self.events[event] = key, label
        self.repeats[key] += 1
        labels = self.seen.setdefault(key, set())
        if label not in labels:
            labels.add(label)
            for cell in self._cells(x):
                self.counts.setdefault(cell, Counter())[label] += 1
                self.contexts.setdefault(cell, set()).add(key)
        return True

    def _rule(self, cell: Cell) -> Rule | None:
        counts = self.counts.get(cell)
        if counts and len(counts) == 1:
            label, n = next(iter(counts.items()))
            if n >= self.limits.support:
                return Rule(cell, label, n)
        return None

    def _witnessed(self, rule: Rule, key: Key) -> bool:
        # Check residual pairs *inside* the proposed branch. A global pair
        # can belong entirely to a different branch with a different label.
        fixed = dict(rule.when)
        free = [i for i, name in enumerate(self.names) if name not in fixed]
        contexts = self.contexts[rule.when]
        return all(any(all(row[i] == key[i] for i in cols) for row in contexts)
                   for cols in combinations(free, min(2, len(free))))

    def _exact(self, key: Key) -> Rule | None:
        if self.repeats[key] >= self.limits.support and len(self.seen[key]) == 1:
            return Rule(tuple(zip(self.names, key)), next(iter(self.seen[key])), self.repeats[key])
        return None

    def rules(self) -> list[Rule]:
        return ([r for cell in sorted(self.counts) if (r := self._rule(cell))]
                + [r for key in sorted(self.seen) if (r := self._exact(key))])

    def predict(self, x: Features) -> Explanation:
        if not self.contract.valid(x):
            return Explanation(None, "schema")
        key = tuple(x[name] for name in self.names)
        if len(self.seen.get(key, ())) > 1:
            return Explanation(None, "conflict")
        if len(self.events) >= self.limits.minimum and (exact := self._exact(key)):
            return Explanation(exact.label, "exact", (exact,))
        if len(self.seen) < self.limits.minimum:
            return Explanation(None, "warmup")
        matches = tuple(r for cell in self._cells(x) if (r := self._rule(cell)))
        if not matches:
            return Explanation(None, "low_support")
        if len({r.label for r in matches}) != 1:
            return Explanation(None, "disagreement", matches)
        if key not in self.seen:
            matches = tuple(r for r in matches if self._witnessed(r, key))
            if not matches:
                return Explanation(None, "novel_pair")
        return Explanation(matches[0].label, "unanimous", matches)
