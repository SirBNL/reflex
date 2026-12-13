"""Validate R2 against the original R0 manifest. Run only on reviewed code."""
from hashlib import sha256
from pathlib import Path
import json
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
MANIFEST_SHA256 = "2f2412f683368d0f183735b6162dfd9ff44b3542e32cc103cfb47e6d18cea92f"
EDITABLE = {"AGENTS.md", "README.md", "verify.py", "reflex_lab/__init__.py"}
R2 = {
    "reflex_lab/r3.py", "reflex_lab/compare.py", "tests/test_r3.py",
    "reports/R3.md", "reports/R3.json",
    "docs/architecture.md", "reports/R2.md", "reports/R2.json",
    "reflex_lab/__main__.py", "reflex_lab/adaptive.py", "reflex_lab/runtime.py",
    "reflex_lab/evaluate.py", "reflex_lab/sim/__init__.py", "reflex_lab/sim/core.py",
    "reflex_lab/sim/coding.py", "reflex_lab/sim/support.py", "reflex_lab/sim/documents.py",
    "tests/test_runtime.py", "tests/test_adaptive.py", "tests/test_sim.py", "tests/test_verify.py",
}


def inventory():
    files = {}
    for p in ROOT.rglob("*"):
        rel = p.relative_to(ROOT)
        if rel.parts[0] in {".git", ".venv", ".pytest_cache"} or "__pycache__" in rel.parts:
            continue
        if p.is_symlink():
            raise SystemExit(f"Unexpected symlink: {rel}")
        if p.is_file() and rel.as_posix() not in {"manifest.json", ".private/reflex-demo.sqlite3"}:
            files[rel.as_posix()] = sha256(p.read_bytes()).hexdigest()
    return files


def validate(manifest: bytes, actual: dict) -> None:
    if sha256(manifest).hexdigest() != MANIFEST_SHA256:
        raise SystemExit("Original manifest changed")
    before = json.loads(manifest)
    frozen = set(before) - EDITABLE
    unexpected = set(actual) - set(before) - R2
    missing = (set(before) | R2) - set(actual)
    modified = {p for p in frozen if actual.get(p) != before[p]}
    empty = {p for p in R2 | EDITABLE if actual.get(p) == sha256(b"").hexdigest()}
    problems = unexpected | missing | modified | empty
    if problems:
        raise SystemExit(f"Unexpected or incomplete diff: {sorted(problems)}")


def main():
    validate((ROOT / "manifest.json").read_bytes(), inventory())
    subprocess.run([sys.executable, "check.py"], cwd=ROOT, check=True)
    stats = json.loads(subprocess.check_output([sys.executable, "grade.py"], cwd=ROOT))
    if stats != json.loads((ROOT / "reports/baseline.json").read_text()):
        raise SystemExit("Baseline mismatch")
    print(json.dumps(stats))
    print("R0_BASELINE_OK R2_FILES_OK (review needed)")


if __name__ == "__main__":
    main()
