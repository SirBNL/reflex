"""Offline agent simulator for choosing a support queue. No tools are dispatched."""
from itertools import product
from pathlib import Path

from . import Audit, Reflex

FIELDS = ("account", "repeat", "late", "priority", "chat")
SCHEMA = {k: ("no", "yes") for k in FIELDS}
NAME = "support.route"


def inputs(bits: str) -> dict:
    return {k: ("yes" if b == "1" else "no") for k, b in zip(FIELDS, bits, strict=True)}


def agent(x: dict, changed: bool) -> str:
    if x["account"] == "no":
        return "triage"
    exception = all(x[k] == "yes" for k in ("repeat", "late", "priority"))
    return "triage" if exception and not changed else "accounts"


def verifier(x: dict, changed: bool) -> str:
    # Separate simulator implementation. The runtime sees only a purchased label.
    flags = tuple(x[k] == "yes" for k in FIELDS)
    eligible = flags[0] and (changed or not all(flags[1:4]))
    return ("triage", "accounts")[eligible]


def demo(path: str | Path = ":memory:", *, color: bool = False) -> str:
    """Run a fresh simulation and render its actual counters and transitions."""
    if str(path) != ":memory:" and Path(path).exists():
        raise ValueError("demo needs a fresh database")
    lines = []

    def line(message, code=""):
        lines.append(f"\033[{code}m{message}\033[0m" if code and color else message)

    line("  REFLEX    /    Support queue    +    offline simulation", "1;36")
    line("")
    line("  Phase                              Tasks    Auto   Agent   Audit   Wrong", "2")
    line("  " + "-" * 72, "2")
    errors = 0
    with Reflex(path, mode="adaptive", audit=Audit(seed=23, interval=10)) as lab:
        route = lab.register(NAME, SCHEMA, ["accounts", "triage"])

        def phase(n, title, bits, size, changed=False):
            nonlocal errors
            x = inputs(bits)
            start = route.stats()
            mark = len(route.history())
            wrong = 0
            for _ in range(size):
                result = route.decide(x, lambda: agent(x, changed),
                                      verify=lambda: verifier(x, changed))
                wrong += result.label != verifier(x, changed)
            errors += wrong
            end = route.stats()
            delta = [end[k] - start[k] for k in ("total", "automatic", "fallback", "audits")]
            bar = "=" * n + "." * (5 - n)
            line(f"  [{bar}]  {title:<23}" + "".join(f"{v:8}" for v in [*delta, wrong]))
            events = route.history()[mark:]
            for event in events:
                if event["event"] == "quarantined":
                    line(f'      #{event["at"]}  Audit disputed {event["expected"]}  /  '
                         f'verified {event["received"]}', "33")
                if event["event"] == "revalidated":
                    line(f'      #{event["at"]}  {event["confirmations"]} confirmations  /  '
                         f'resumed {event["label"]}', "32")
            retired = sum(e["event"] == "retired" for e in events)
            if retired:
                line(f"      Retired {retired} contradicted paths", "2")

        phase(1, "Cold start", "10000", 3)
        labels = 0
        for bits in map("".join, product("01", repeat=5)):
            if bits.startswith("1111"):
                continue
            x = inputs(bits)
            route.observe(bits, x, verifier(x, False))
            labels += 1
        p = route.explain(inputs("11110"))
        line(f"      Learned from {labels} paid examples  /  {len(p.rules)} paths propose {p.label}", "36")
        phase(2, "Repeat requests", "10000", 80)
        phase(3, "Hidden exception", "11110", 24)
        phase(4, "Same input, new policy", "11110", 24, True)
        phase(5, "After the change", "11110", 60, True)
        c = route.stats()
    calls = int(c["calls"]) + labels
    n = c["total"]
    line("  " + "-" * 72, "2")
    line(f'  {c["fallback"]} agent + {labels} calibration + {c["audits"]} audit = {calls} simulated calls')
    line(f"  {n - calls}/{n} calls saved ({1 - calls/n:.1%})    |    {n - errors}/{n} correct decisions", "1;36")
    return "\n".join(lines)
