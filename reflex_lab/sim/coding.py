"""Repository intake, lockfile resolution, test planning and runner dispatch."""
from .core import BINARY, REGION, SIZE, Domain, Features, Session, Spec, Tool

STACK = ("web", "python", "mixed")
LOCK = ("npm", "pnpm", "missing")
MANAGER = ("npm", "pnpm", "pip", "review")
SUITE = ("unit", "full", "lint")
OS = ("linux", "mac")
STEPS = {
    "project": Spec(STACK, dict(js=BINARY, py=BINARY, os=OS, size=SIZE, region=REGION)),
    "packages": Spec(MANAGER, dict(stack=STACK, lock=LOCK, workspace=BINARY, os=OS, region=REGION)),
    "tests": Spec(SUITE, dict(stack=STACK, change=("docs", "api", "ui"), size=SIZE,
                              workspace=BINARY, region=REGION)),
    "runner": Spec(("local", "pool", "manual"), dict(suite=SUITE, manager=MANAGER, os=OS,
                                                      size=SIZE, region=REGION)),
}


def workflow(s: Session) -> None:
    pick = s.rng.choice
    region = pick(REGION)
    size = "large" if s.chance(.32, .78) else "small"
    os = "mac" if s.hard or s.chance(.18, .64) else "linux"
    workspace = "yes" if s.hard or s.chance(.27, .61) else "no"
    js, py = pick([("yes", "no")] * 4 + [("no", "yes")] * 3 + [("yes", "yes")])
    lock = "npm" if s.hard else pick(("npm", "pnpm", "npm", "pnpm", "missing"))
    change = pick(("docs", "api", "ui", "api"))
    stack = s.choose("project", js=js, py=py, os=os, size=size, region=region)
    manager = s.choose("packages", stack=stack, lock=lock, workspace=workspace, os=os, region=region)
    suite = s.choose("tests", stack=stack, change=change, size=size, workspace=workspace, region=region)
    if change != "docs":
        s.tool(s.choose("runner", suite=suite, manager=manager, os=os, size=size, region=region))
    else:
        s.tool("docs-preview")


def agent(step: str, x: Features, rev: int) -> str:
    if step == "project":
        if x["py"] == "no":
            return "web"
        return "mixed" if x["js"] == "yes" else "python"
    if step == "packages":
        if x["stack"] == "python":
            return "pip"
        if x["lock"] == "missing":
            return "review"
        if x["workspace"] == "yes" and (rev == 2 or x["os"] == "mac"):
            return "pnpm"
        return x["lock"]
    if step == "tests":
        if x["change"] == "docs":
            return "lint"
        return "full" if x["stack"] == "mixed" or x["change"] == "api" else "unit"
    if x["manager"] == "review":
        return "manual"
    return "pool" if x["suite"] == "full" or x["size"] == "large" else "local"


def check(step: str, x: Features, rev: int, label: str) -> bool:
    # Independent conformance checks, including runner capacity and lock constraints.
    if step == "project":
        return (x["js"], x["py"]) == {"mixed": ("yes", "yes"), "python": ("no", "yes"),
                                      "web": ("yes", "no")}[label]
    if step == "packages":
        if x["stack"] != "python" and x["lock"] != "missing":
            pinned = (x["workspace"], x["os"]) == ("yes", "mac")
            enforced = rev == 2 and x["workspace"] == "yes"
            return label == ("pnpm" if pinned or enforced else x["lock"])
        return label == ("pip" if x["stack"] == "python" else "review")
    if step == "tests":
        return label == {"docs": "lint", "api": "full",
                         "ui": "unit" if x["stack"] != "mixed" else "full"}[x["change"]]
    if label == "manual" or x["manager"] == "review":
        return label == "manual" and x["manager"] == "review"
    return (label == "local") == (x["size"] == "small" and x["suite"] != "full")


TOOLS = {
    "local": Tool("unit-results", .9), "pool": Tool("build-report", .72),
    "manual": Tool("review-request", .95), "docs-preview": Tool("preview", .8),
}
CODING = Domain("coding", STEPS, TOOLS, workflow, agent, check)
