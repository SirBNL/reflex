"""Provider adapter. The default transport is a local deterministic mock."""
import json
from typing import Callable

from reflex_decisions import Reflex

LABELS = ["accounts", "support"]
SCHEMA = {"topic": ["invoice", "outage"]}


def provider(transport: Callable[[dict], dict], model: str, x: dict) -> str:
    schema = {"type": "object", "properties": {"queue": {"type": "string", "enum": LABELS}},
              "required": ["queue"], "additionalProperties": False}
    response = transport({
        "model": model,
        "messages": [
            {"role": "system", "content": "Route invoices to accounts and outages to support."},
            {"role": "user", "content": json.dumps(x)}],
        "response_format": {"type": "json_schema", "json_schema": {
            "name": "route", "strict": True, "schema": schema}},
    })
    result = json.loads(response["choices"][0]["message"]["content"])
    if type(result) is not dict or set(result) != {"queue"} or result["queue"] not in LABELS:
        raise ValueError("unexpected provider output")
    return result["queue"]


def mock(payload: dict) -> dict:
    topic = json.loads(payload["messages"][-1]["content"])["topic"]
    label = {"invoice": "accounts", "outage": "support"}[topic]
    return {"choices": [{"message": {"content": json.dumps({"queue": label})}}]}


def main():
    x = {"topic": "invoice"}
    with Reflex(mode="adaptive") as lab:
        route = lab.register("desk", SCHEMA, LABELS)
        for i in range(3):
            r = route.decide(x, lambda: provider(mock, "local", x), verify=lambda: "accounts")
            print(r.source, r.label)
            if i == 0:
                # A separate, simulated receipt from the accounting system.
                route.feedback("ledger:7", r.ticket, "accounts")


if __name__ == "__main__":
    main()
