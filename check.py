"""One offline check. Never overwrite the reference benchmark."""
import json
import unittest
from pathlib import Path
from reflex_lab.bench import report

if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    tests = unittest.defaultTestLoader.discover(str(root / "tests"), top_level_dir=str(root))
    if not tests.countTestCases():
        raise SystemExit("No tests discovered")
    if not unittest.TextTestRunner().run(tests).wasSuccessful():
        raise SystemExit(1)
    result = report()
    if result != json.loads((root / "reports" / "bench.json").read_text()):
        raise SystemExit("Reference mismatch. Inspect changes before updating the snapshot.")
    print("Matched synthetic benchmark. Budget = four extra labels per split.")
    for row in result["rows"]:
        if row["extra_labels_per_run"] == 4:
            print(row["task"], row["policy"], "coverage", row["coverage"],
                  "wrong", row["wrong"], "of", row["routed"])
