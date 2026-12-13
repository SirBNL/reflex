"""A local host owns tool dispatch and independently checks a changed queue policy."""
from reflex_decisions import Audit, Reflex


def run():
    x = {"kind": "refund"}
    tools = {"billing": lambda: "billing form", "desk": lambda: "desk form"}
    with Reflex(mode="adaptive", audit=Audit(seed=4, interval=6, budget=40)) as lab:
        route = lab.register("forms", {"kind": ["refund", "delivery"]}, list(tools))
        route.observe("approved-1", x, "billing")
        for i in range(30):
            # External ledger changes without a registration change.
            approved = {"refund": "billing" if i < 10 else "desk", "delivery": "desk"}

            def agent():
                return "billing" if x["kind"] == "refund" and i < 10 else "desk"

            def verify():
                return approved[x["kind"]]

            result = route.decide(x, agent, verify=verify)
            # A local read-only template lookup. No arbitrary label execution.
            yield i, result.source, tools[result.label](), result.audit


if __name__ == "__main__":
    for row in run():
        print(*row)
