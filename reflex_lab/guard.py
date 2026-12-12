"""Conservative alternative for small, completely enumerated categorical domains."""
from collections import Counter
from itertools import permutations
from math import prod
from .engine import Decision, Learner


class Guarded(Learner):
    """Keep every consistent single key and every switch between two single keys.

    Each branch fits its own table. An unknown branch can still explain any label,
    so it blocks automatic recommendations. This costs coverage by design.
    """
    def __init__(self, schema, labels, *, revision, support=2):
        super().__init__(schema, labels, revision=revision, support=support)
        if len(schema) > 8 or prod(map(len, self.schema.values())) > 1024:
            raise ValueError("use a smaller domain")

    def _fit(self):
        super()._fit()
        n = len(self.names)
        patterns = [(None, None, i, i) for i in range(n)]
        for gate, yes, no in permutations(range(n), 3):
            values = sorted(self.schema[self.names[gate]])
            for value in (values[:1] if len(values) == 2 else values):
                patterns.append((gate, value, yes, no))
        self.versions = {}
        for rule in patterns:
            lookup = {}
            for key, label in self.rows.values():
                if key in self.conflicts:
                    continue
                cell = self._cell(rule, key)
                counts = lookup.setdefault(cell, Counter())
                counts[label] += 1
                if len(counts) > 1:
                    break
            else:
                self.versions[rule] = lookup

    @staticmethod
    def _cell(rule, key):
        gate, value, yes, no = rule
        index = yes if gate is None or key[gate] == value else no
        return index, key[index]

    def _choices(self, key):
        return Counter(next(iter(table.get(self._cell(rule, key), {})), None)
                       for rule, table in getattr(self, "versions", {}).items())

    def predict(self, x, *, revision):
        if revision != self.revision or not self.valid(x):
            return super().predict(x, revision=revision)
        key = self._key(x)
        if key in self.conflicts:
            return Decision(None, "conflict")
        if len({y for k, y in self.rows.values() if k not in self.conflicts}) < 2:
            return Decision(None, "insufficient_evidence")
        choices = self._choices(key)
        if len(choices) != 1 or None in choices:
            return Decision(None, "alternative_explanation")
        label = next(iter(choices))
        # At least one consistent rule must have repeated evidence for this cell.
        witnesses = set()
        for rule, table in self.versions.items():
            if table[self._cell(rule, key)][label] >= self.support:
                witnesses.add(tuple(self.names[i] for i in dict.fromkeys(
                    [rule[0], rule[2], rule[3]]) if i is not None))
        if not witnesses:
            return Decision(None, "low_support")
        return Decision(label, "agreement", tuple(sorted(witnesses)))

    def suggest(self, pool, *, revision):
        if revision != self.revision:
            return None
        best, index = (0, 0), None
        known = {key for key, _ in self.rows.values()}
        for i, x in enumerate(pool):
            if not self.valid(x) or self._key(x) in known:
                continue
            votes = self._choices(self._key(x))
            unknown = votes.pop(None, 0)
            score = (sum(votes.values()) - max(votes.values(), default=0), unknown)
            if score > best:
                best, index = score, i
        return index
