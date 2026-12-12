"""Document intake with conflicting markers, OCR and retention changes."""
from .core import BINARY, REGION, SIZE, Domain, Features, Session, Spec, Tool

KIND = ("invoice", "agreement", "unknown")
METHOD = ("ocr", "tables", "text")
CHECK = ("human", "totals", "signature")
STEPS = {
    "classify": Spec(KIND, dict(amount=BINARY, clauses=BINARY, scan=BINARY, size=SIZE, region=REGION)),
    "extract": Spec(METHOD, dict(kind=KIND, scan=BINARY, size=SIZE, grid=BINARY, region=REGION)),
    "validate": Spec(CHECK, dict(kind=KIND, method=METHOD, blur=BINARY, size=SIZE, region=REGION)),
    "archive": Spec(("vault", "standard"), dict(check=CHECK, personal=BINARY, size=SIZE,
                                              scan=BINARY, region=REGION)),
}


def workflow(s: Session) -> None:
    pick = s.rng.choice
    region = pick(REGION)
    size = "large" if s.chance(.33, .71) else "small"
    scan = "yes" if s.hard or s.chance(.36, .58) else "no"
    blur = "yes" if s.hard or s.chance(.11, .38) else "no"
    grid, personal = pick(BINARY), pick(BINARY)
    amount, clauses = pick([("yes", "no")] * 4 + [("no", "yes")] * 3 +
                           [("yes", "yes"), ("no", "no")])
    kind = s.choose("classify", amount=amount, clauses=clauses, scan=scan, size=size, region=region)
    method = s.choose("extract", kind=kind, scan=scan, size=size, grid=grid, region=region)
    check = s.choose("validate", kind=kind, method=method, blur=blur, size=size, region=region)
    if amount == clauses:
        s.tool("resolve-ambiguity")
    else:
        s.tool(s.choose("archive", check=check, personal=personal, size=size, scan=scan, region=region))


def agent(step: str, x: Features, rev: int) -> str:
    if step == "classify":
        if x["amount"] == x["clauses"]:
            return "unknown"
        return "invoice" if x["amount"] == "yes" else "agreement"
    if step == "extract":
        if x["scan"] == "yes":
            return "ocr"
        return "tables" if x["kind"] == "invoice" and x["grid"] == "yes" else "text"
    if step == "validate":
        if x["method"] == "ocr" and x["blur"] == "yes":
            return "human"
        return {"invoice": "totals", "agreement": "signature", "unknown": "human"}[x["kind"]]
    if x["personal"] == "yes" or (rev == 2 and x["check"] == "signature"):
        return "vault"
    return "standard"


def check(step: str, x: Features, rev: int, label: str) -> bool:
    if step == "classify":
        markers = (x["amount"], x["clauses"])
        return label == {("yes", "no"): "invoice", ("no", "yes"): "agreement"}.get(markers, "unknown")
    if step == "extract":
        if x["scan"] == "no":
            return label == ("tables" if (x["grid"], x["kind"]) == ("yes", "invoice") else "text")
        return label == "ocr"
    if step == "validate":
        readable = x["blur"] == "no" or x["method"] != "ocr"
        if label == "human":
            return not readable or x["kind"] == "unknown"
        return readable and x["kind"] == {"totals": "invoice", "signature": "agreement"}[label]
    public = x["personal"] == "no" and (rev == 1 or x["check"] != "signature")
    return (label == "standard") == public


TOOLS = {
    "resolve-ambiguity": Tool("review-ticket", .92), "vault": Tool("sealed-copy", .70),
    "standard": Tool("indexed-copy", .85),
}
DOCUMENTS = Domain("documents", STEPS, TOOLS, workflow, agent, check)
