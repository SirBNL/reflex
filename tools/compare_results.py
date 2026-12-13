"""Compare complete R3 or v1 results, excluding only machine timings."""
from argparse import ArgumentParser
import json
from pathlib import Path


def deterministic(value):
    if isinstance(value, dict):
        return {key: deterministic(v) for key, v in value.items()
                if key not in {"mean_us", "p95_us", "learning_ms", "persistence_ms"}}
    if isinstance(value, list):
        return [deterministic(v) for v in value]
    return value


def compare(expected: Path, actual: Path) -> None:
    a, b = [deterministic(json.loads(path.read_text())) for path in (expected, actual)]
    if a != b:
        raise SystemExit(f"Results differ from {expected}")
    print(f"Matched {expected.name} excluding local timings")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("expected", type=Path)
    parser.add_argument("actual", type=Path)
    args = parser.parse_args()
    compare(args.expected, args.actual)
