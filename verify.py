"""Validate the offline starter or the R1 diff. Run only on reviewed code."""
from hashlib import sha256
from pathlib import Path
import json
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
ALLOWED = {"reflex_lab/candidate.py", "tests/test_candidate.py", "reports/R1.md"}


def inventory():
    files = {}
    for p in ROOT.rglob("*"):
        rel = p.relative_to(ROOT)
        if rel.parts[0] in {".git", ".venv", ".pytest_cache"} or "__pycache__" in rel.parts:
            continue
        if p.is_symlink():
            raise SystemExit(f"Unexpected symlink: {rel}")
        if p.is_file() and rel.as_posix() != "manifest.json":
            files[rel.as_posix()] = sha256(p.read_bytes()).hexdigest()
    return files


def main():
    before = json.loads((ROOT / "manifest.json").read_text())
    actual = inventory()
    changed = {path for path in set(before) | set(actual) if actual.get(path) != before.get(path)}
    if changed and changed != ALLOWED:
        raise SystemExit(f"Unexpected or incomplete diff: {sorted(changed)}. Expected baseline or {sorted(ALLOWED)}")
    if changed and any(not (ROOT / p).read_text().strip() for p in ALLOWED):
        raise SystemExit("Empty R1 deliverable")
    subprocess.run([sys.executable, "check.py"], cwd=ROOT, check=True)
    stats = json.loads(subprocess.check_output([sys.executable, "grade.py"], cwd=ROOT))
    if not changed and stats != json.loads((ROOT / "reports/baseline.json").read_text()):
        raise SystemExit("Baseline mismatch")
    if changed and stats["model"] != "Candidate":
        raise SystemExit("Expected Candidate")
    print(json.dumps(stats))
    print("R1_FILES_OK (review needed)" if changed else "BASELINE_OK")


if __name__ == "__main__":
    main()
