"""Run from the checkout with python -m examples.minimal."""
from reflex_decisions import Reflex


def agent():
    return "review"


def main():
    with Reflex(mode="adaptive") as lab:
        route = lab.register("queue", {"tier": ["free", "pro"]}, ["review", "priority"])
        x = {"tier": "pro"}
        route.observe("receipt-7", x, "priority")
        answer = route.decide(x, agent, verify=lambda: "priority")
        print(answer.source, answer.label)


if __name__ == "__main__":
    main()
