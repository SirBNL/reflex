"""Helpdesk triage with a changing escalation SLA."""
from .core import BINARY, REGION, Domain, Features, Session, Spec, Tool

INTENT = ("billing", "technical", "identity", "clarify")
PRIORITY = ("normal", "urgent", "critical")
TIER = ("free", "pro")
CHANNEL = ("chat", "email")
STEPS = {
    "intent": Spec(INTENT, dict(topic=("charge", "login", "outage", "unclear"), tier=TIER,
                                channel=CHANNEL, repeat=BINARY, region=REGION)),
    "priority": Spec(PRIORITY, dict(intent=INTENT, tier=TIER, blocked=BINARY, channel=CHANNEL,
                                    region=REGION)),
    "escalate": Spec(("queue", "page"), dict(priority=PRIORITY, repeat=BINARY, tier=TIER,
                                             overdue=BINARY, region=REGION)),
    "desk": Spec(("accounts", "operations", "duty"), dict(intent=INTENT, route=("queue", "page"),
                                                           channel=CHANNEL, tier=TIER, region=REGION)),
}


def workflow(s: Session) -> None:
    pick = s.rng.choice
    region, channel = pick(REGION), pick(CHANNEL)
    tier = "pro" if s.chance(.38, .69) else "free"
    topic = "outage" if s.hard else pick(("charge", "charge", "login", "outage", "unclear"))
    repeat = "yes" if s.hard or s.chance(.21, .53) else "no"
    overdue = "yes" if s.hard or s.chance(.14, .49) else "no"
    blocked = "yes" if s.chance(.32, .62) else "no"
    intent = s.choose("intent", topic=topic, tier=tier, channel=channel, repeat=repeat, region=region)
    priority = s.choose("priority", intent=intent, tier=tier, blocked=blocked,
                        channel=channel, region=region)
    route = s.choose("escalate", priority=priority, repeat=repeat, tier=tier, overdue=overdue,
                     region=region)
    if topic == "unclear":
        s.tool("request-context")
    else:
        s.tool(s.choose("desk", intent=intent, route=route, channel=channel, tier=tier, region=region))


def agent(step: str, x: Features, rev: int) -> str:
    if step == "intent":
        return {"charge": "billing", "login": "identity", "outage": "technical",
                "unclear": "clarify"}[x["topic"]]
    if step == "priority":
        if x["intent"] == "technical" and x["blocked"] == "yes":
            return "critical"
        return "urgent" if x["tier"] == "pro" or x["blocked"] == "yes" else "normal"
    if step == "escalate":
        if x["priority"] == "critical":
            return "page"
        if x["overdue"] == "yes" and (rev == 2 or x["repeat"] == "yes"):
            return "page"
        return "queue"
    if x["route"] == "page":
        return "duty"
    return "operations" if x["intent"] == "technical" else "accounts"


def check(step: str, x: Features, rev: int, label: str) -> bool:
    if step == "intent":
        return x["topic"] == dict(technical="outage", billing="charge",
                                  identity="login", clarify="unclear")[label]
    if step == "priority":
        if x["blocked"] == "no":
            return label == ("normal" if x["tier"] == "free" else "urgent")
        return label == ("critical" if x["intent"] == "technical" else "urgent")
    if step == "escalate":
        exempt = rev == 1 and x["repeat"] == "no"
        may_wait = x["priority"] != "critical" and (exempt or x["overdue"] == "no")
        return (label == "queue") == may_wait
    if label == "duty" or x["route"] == "page":
        return label == "duty" and x["route"] == "page"
    return (label == "operations") == (x["intent"] == "technical")


TOOLS = {
    "request-context": Tool("clarification", .90), "duty": Tool("page-receipt", .95),
    "operations": Tool("incident-ticket", .78), "accounts": Tool("case-number", .85),
}
SUPPORT = Domain("support", STEPS, TOOLS, workflow, agent, check)
