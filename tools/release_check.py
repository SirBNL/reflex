"""Full local release check. Requires CPython 3.12 with setuptools and wheel."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import venv

from .compare_results import compare

ROOT = Path(__file__).resolve().parents[1]


def run(*args, cwd=ROOT, capture=False):
    return subprocess.run([str(a) for a in args], cwd=cwd, check=True, text=True,
                          stdout=subprocess.PIPE if capture else None).stdout


def install(tmp):
    source = tmp / "source"
    source.mkdir()
    for f in ("pyproject.toml", "README.md", "LICENSE"):
        shutil.copy2(ROOT / f, source / f)
    for package in ("reflex_decisions", "reflex_lab"):
        shutil.copytree(ROOT / package, source / package,
                        ignore=shutil.ignore_patterns("__pycache__"))
    run(sys.executable, "-m", "pip", "wheel", "--no-index", "--no-deps",
        "--no-build-isolation", "--no-cache-dir", "-w", tmp, source, cwd=tmp)
    wheel, = tmp.glob("*.whl")
    env = tmp / "env"
    venv.create(env, with_pip=True)
    python = env / "bin/python"
    command = env / "bin/reflex-decisions"
    run(python, "-I", "-m", "pip", "install", "--no-index", "--no-deps", wheel, cwd=tmp)
    run(python, "-I", "-c",
        "from importlib.metadata import version; import reflex_decisions as r; "
        "assert version('sirbnl-reflex-decisions') == r.__version__; "
        "from reflex_decisions.benchmark import benchmark; import reflex_lab.compare", cwd=tmp)
    transcript = (ROOT / "reports/demo.txt").read_text()
    for args in ((command, "demo", "--non-interactive"),
                 (python, "-I", "-m", "reflex_decisions", "demo", "--plain")):
        if run(*args, cwd=tmp, capture=True) != transcript:
            raise SystemExit("Installed demo mismatch")
    print("Offline wheel and isolated CLI matched")


def main():
    run(sys.executable, "verify.py")
    with tempfile.TemporaryDirectory() as folder:
        tmp = Path(folder)
        for name, args in (("R3", ("reflex_lab.compare",)),
                           ("V1", ("reflex_decisions", "benchmark"))):
            output = tmp / f"{name}.json"
            run(sys.executable, "-m", *args, "--output", output)
            compare(ROOT / "reports" / output.name, output)
        install(tmp)


if __name__ == "__main__":
    main()
