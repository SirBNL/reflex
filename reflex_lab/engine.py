"""Small categorical decision tables. Only shadow predictions, never tool calls."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from itertools import combinations


@dataclass(frozen=True)
class Decision:
    label: str | None
    reason: str
    keys: tuple[tuple[str, ...], ...] = ()


class Learner:
    """Learn the smallest consistent feature sets, up to a fixed width.

    Agreement is relative to the chosen hypothesis class, not proof of correctness.
    Refit per task and revision. All rows must have externally verified labels.
    """
    def __init__(self, schema, labels, *, revision, width=2, support=2):
        self.schema = {k: frozenset(v) for k, v in schema.items()}
        self.names = tuple(sorted(self.schema))
        self.labels = frozenset(labels)
        if not (1 <= len(self.names) <= 16 and 1 <= width <= 3 and support >= 1):
            raise ValueError("invalid limits")
        if not revision or not self.labels or not all(self.schema.values()):
            raise ValueError("empty contract")
        self.revision, self.width, self.support = revision, width, support
        self.rows = {}
        self.tables = {}
        self.conflicts = set()

    def valid(self, x):
        return (isinstance(x, dict) and x.keys() == self.schema.keys()
                and all(isinstance(v, str) and v in self.schema[k] for k, v in x.items()))

    def _key(self, x):
        return tuple(x[n] for n in self.names)

    def teach(self, event_id, x, label, *, revision):
        if (revision != self.revision or not self.valid(x)
                or label not in self.labels or not isinstance(event_id, str) or not event_id):
            raise ValueError("invalid training event")
        row = self._key(x), label
        if event_id in self.rows:
            if row != self.rows[event_id]:
                raise ValueError("conflicting event id")
            return
        self.rows[event_id] = row
        self._fit()

    def _fit(self):
        self.tables.clear()
        labels = defaultdict(set)
        for key, label in self.rows.values():
            labels[key].add(label)
        self.conflicts = {key for key, values in labels.items() if len(values) > 1}
        for size in range(1, min(self.width, len(self.names)) + 1):
            for cols in combinations(range(len(self.names)), size):
                table = defaultdict(Counter)
                for key, label in self.rows.values():
                    if key not in self.conflicts:
                        table[tuple(key[i] for i in cols)][label] += 1
                if table and all(len(counts) == 1 for counts in table.values()):
                    self.tables[cols] = dict(table)
            if self.tables:
                break

    def _votes(self, key):
        for cols, table in self.tables.items():
            counts = table.get(tuple(key[i] for i in cols))
            yield next(iter(counts.items())) if counts else (None, 0)

    def predict(self, x, *, revision):
        if revision != self.revision:
            return Decision(None, "revision")
        if not self.valid(x):
            return Decision(None, "schema")
        key = self._key(x)
        if key in self.conflicts:
            return Decision(None, "conflict")
        keys = tuple(tuple(self.names[i] for i in cols) for cols in self.tables)
        if len({y for k, y in self.rows.values() if k not in self.conflicts}) < 2 or not keys:
            return Decision(None, "insufficient_evidence")
        votes = list(self._votes(key))
        if any(y is None for y, _ in votes):
            return Decision(None, "unseen", keys)
        if len({y for y, _ in votes}) > 1:
            return Decision(None, "disagreement", keys)
        if min(n for _, n in votes) < self.support:
            return Decision(None, "low_support", keys)
        return Decision(votes[0][0], "agreement", keys)

    def suggest(self, pool, *, revision):
        """Index of the largest worst-case elimination among disagreeing tables."""
        if revision != self.revision:
            return None
        best, index = 0, None
        for i, x in enumerate(pool):
            if not self.valid(x) or self._key(x) in self.conflicts:
                continue
            votes = Counter(y for y, _ in self._votes(self._key(x)) if y is not None)
            score = sum(votes.values()) - max(votes.values(), default=0)
            if score > best:
                best, index = score, i
        return index
