"""Validated, replayable evidence records. The SQLite spend ledger is separate."""
from dataclasses import dataclass

from reflex_lab.adaptive import Explanation, Features, token

from .policy import Evidence, Plan


@dataclass(frozen=True)
class Result:
    label: str
    automatic: bool
    explanation: Explanation
    ticket: str | None
    source: str
    audit: str | None


class Journal(Evidence):
    def __init__(self, *args):
        super().__init__(*args)
        self.records: list[list] = []
        self.events: dict[str, list] = {}
        self.issued: set[str] = set()
        self.tickets: dict[str, tuple] = {}
        self.answered: dict[str, str] = {}
        self.visits: dict[tuple, int] = {}

    def replay(self, records: list, name: str) -> None:
        if type(records) is not list:
            raise ValueError("expected record list")
        for record in records:
            if type(record) is not list or not record:
                raise ValueError("invalid record")
            match record:
                case ["observe" | "feedback", _, _, _]:
                    if not self.learn(record):
                        raise ValueError("duplicate event")
                case ["request", x, mode, *_]:
                    self.request(record, self.plan(x, mode, name))
                case ["invalidate"]:
                    self.invalidate()
                case _:
                    raise ValueError("unknown record")

    def invalidate(self) -> None:
        self.tickets.clear()
        self.answered.clear()
        self.records.append(["invalidate"])

    def learn(self, record: list) -> bool:
        kind, event, subject, label = record
        if token(event) in self.events:
            if self.events[event] != record:
                raise ValueError("conflicting event id")
            return False
        if kind == "observe":
            self.accept(subject, label, self.sequence + 1, self.tick)
            self.sequence += 1
        else:
            if token(subject) not in self.tickets:
                raise ValueError("unknown or invalidated ticket")
            if subject in self.answered:
                if label != self.answered[subject]:
                    raise ValueError("contradictory feedback for one ticket")
                raise ValueError("ticket already verified")
            x, seq, tick, visit = self.tickets[subject]
            key = self.key(x)
            recent = seq > self.last.get(key, 0)
            self.accept(x, label, seq, tick)
            if recent:
                self.hits[key] = self.visits.get(key, 0) - visit
            self.answered[subject] = label
        self.events[event] = record
        self.records.append(record)
        return True

    def request(self, record: list, plan: Plan) -> dict:
        _, x, mode, ticket, status, checked, learn, failed = record
        if mode not in ("shadow", "adaptive", "calibrate") or not self.contract.valid(x):
            raise ValueError("invalid request")
        if type(learn) is not bool or type(failed) is not bool:
            raise ValueError("invalid flags")
        if token(ticket) in self.issued:
            raise ValueError("duplicate ticket")
        if status not in ("skip", "missing", "exhausted", "unavailable", "verified", "error"):
            raise ValueError("invalid audit status")
        if (status == "skip") != (plan.due is None):
            raise ValueError("inconsistent audit")
        if status == "error" and not failed:
            raise ValueError("unreported verifier failure")
        if failed and can_return(plan, mode, checked):
            raise ValueError("automatic request cannot have a failed callback")
        if mode == "calibrate" and not learn:
            raise ValueError("invalid calibration record")
        if (checked is not None) != (status == "verified"):
            raise ValueError("inconsistent receipt")
        if checked is not None and token(checked) not in self.contract.labels:
            raise ValueError("verifier outside contract")
        self.issued.add(ticket)
        self.sequence += 1
        key = self.key(x)
        if mode != "shadow":
            self.tick += 1
            self.visits[key] = self.visits.get(key, 0) + 1
            self.hits[key] += 1
        if learn:
            self.tickets[ticket] = x, self.sequence, self.tick, self.visits.get(key, 0)
        if plan.due:
            self.note("audit", key, reason=plan.due, status=status,
                      proposed=plan.proposal.label, verified=checked)
        if checked is not None and learn:
            self.accept(x, checked, self.sequence, self.tick)
            self.answered[ticket] = checked
        self.records.append(record)
        automatic = can_return(plan, mode, checked)
        fallback = not automatic and status != "error"
        scored = not failed and mode != "calibrate"
        return dict(total=int(scored), automatic=int(automatic and scored),
                    fallback=int(fallback and mode != "calibrate"),
                    calibration=int(fallback and mode == "calibrate"),
                    audits=int(status in ("verified", "unavailable", "error")),
                    unavailable=int(status in ("missing", "unavailable", "error")),
                    exhausted=int(status == "exhausted"), failures=int(failed),
                    adaptive=int(mode != "shadow"))


def can_return(plan: Plan, mode: str, checked: str | None) -> bool:
    label = plan.proposal.label
    return (mode != "shadow" and label is not None
            and (not plan.due or checked == label))
