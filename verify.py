"""Validate R0 through v1 and the original R0 manifest. Run only on reviewed code."""
from hashlib import sha256
from pathlib import Path
import json
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
MANIFEST_SHA256 = "2f2412f683368d0f183735b6162dfd9ff44b3542e32cc103cfb47e6d18cea92f"
EDITABLE = {"AGENTS.md", "README.md", "verify.py", "reflex_lab/__init__.py"}
LEGACY = {
    "reflex_lab/r3.py", "reflex_lab/compare.py", "tests/test_r3.py",
    "reports/R3.md", "reports/R3.json",
    "docs/architecture.md", "reports/R2.md", "reports/R2.json",
    "reflex_lab/__main__.py", "reflex_lab/adaptive.py", "reflex_lab/runtime.py",
    "reflex_lab/evaluate.py", "reflex_lab/sim/__init__.py", "reflex_lab/sim/core.py",
    "reflex_lab/sim/coding.py", "reflex_lab/sim/support.py", "reflex_lab/sim/documents.py",
    "tests/test_runtime.py", "tests/test_adaptive.py", "tests/test_sim.py", "tests/test_verify.py",
}


V1 = {
    "LICENSE",
    "README-FA.md",
    "assets/readme-hero.svg",
    "assets/readme-architecture-dark.svg",
    "assets/readme-architecture-light.svg",
    "assets/readme-benchmarks-dark.svg",
    "assets/readme-benchmarks-light.svg",
    "assets/readme-hero-dark.svg",
    "assets/readme-hero-light.svg",
    "assets/readme-lifecycle-dark.svg",
    "assets/readme-lifecycle-light.svg",
    "assets/readme-demo.svg",
    "assets/readme-results.svg",
    "tools/render_readme.py",
    ".github/workflows/ci.yml",
    "CHANGELOG.md",
    "CONTRIBUTING.md",
    "RELEASE.md",
    "assets/demo.svg",
    "assets/reflex.svg",
    "assets/savings.svg",
    "assets/status.svg",
    "docs/R2-architecture.md",
    "docs/auditing.md",
    "docs/benchmarks.md",
    "docs/integrations.md",
    "docs/limitations.md",
    "docs/quickstart.md",
    "examples/minimal.py",
    "examples/openai_compatible.py",
    "examples/structured.py",
    "examples/workflow.py",
    "pyproject.toml",
    "reflex_decisions/__init__.py",
    "reflex_decisions/__main__.py",
    "reflex_decisions/benchmark.py",
    "reflex_decisions/demo.py",
    "reflex_decisions/journal.py",
    "reflex_decisions/policy.py",
    "reflex_decisions/py.typed",
    "reflex_decisions/sdk.py",
    "reports/V1.json",
    "reports/V1.md",
    "reports/demo.txt",
    "tests/test_benchmark.py",
    "tests/test_examples.py",
    "tests/test_recovery.py",
    "tests/test_release.py",
    "tests/test_sdk.py",
    "tools/compare_results.py",
    "tools/release_check.py",
    "tools/render.py",
}
# Historical callers use R2 as the complete post-R0 inventory.
R2 = LEGACY | V1
LEGACY_SHA256 = "164f52e225c8bad95a9a78b3edd3dcc751a19a4aab3ad9ad6b78b85e0e8a5c5e"


def validate_legacy(actual: dict) -> None:
    """Pin R2 and R3 at 70cad97, including the archived architecture."""
    digest = sha256()
    frozen = (LEGACY - {"docs/architecture.md"}) | {"reflex_lab/__init__.py"}
    for path in sorted(frozen) + ["docs/architecture.md"]:
        name = "docs/R2-architecture.md" if path == "docs/architecture.md" else path
        digest.update(f"{path} {actual.get(name)}\n".encode())
    if digest.hexdigest() != LEGACY_SHA256:
        raise SystemExit("Frozen R2 or R3 file changed")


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
    actual = inventory()
    validate((ROOT / "manifest.json").read_bytes(), actual)
    validate_legacy(actual)
    subprocess.run([sys.executable, "check.py"], cwd=ROOT, check=True)
    stats = json.loads(subprocess.check_output([sys.executable, "grade.py"], cwd=ROOT))
    if stats != json.loads((ROOT / "reports/baseline.json").read_text()):
        raise SystemExit("Baseline mismatch")
    print(json.dumps(stats))
    print("R0_BASELINE_OK R2_FILES_OK R3_FILES_OK V1_FILES_OK (review needed)")


if __name__ == "__main__":
    main()
