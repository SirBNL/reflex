"""Command line entry points for the offline lab."""
import argparse
from dataclasses import asdict
from itertools import product
import json
from pathlib import Path

from .evaluate import SEEDS, benchmark
from .runtime import Reflex
from .sim import CODING

NAME = "coding.packages"
PROBE = dict(stack="web", lock="npm", workspace="yes", os="linux", region="north")


def demo(path: Path) -> None:
    spec = CODING.steps["packages"]
    contexts = [dict(zip(spec.schema, values)) for values in product(*spec.schema.values())]
    print("Coding assistant | web workspace on Linux with an npm lock")
    with Reflex(path, mode="adaptive") as lab:
        for rev in (1, 2):
            if rev == 2:
                print("Policy change | pin pnpm in all workspaces. Previous rules invalidated.")
            decision = lab.register(NAME, spec.schema, spec.labels, revision=str(rev))
            for n, x in enumerate(contexts):
                if n % 24 == 0:
                    result = decision.decide(PROBE, lambda: CODING.agent("packages", PROBE, rev))
                    source = "automatic" if result.automatic else "fallback"
                    print(f"v{rev} | {n:3} verified | {source:9} | {result.label:4} | "
                          f"{result.explanation.reason}")
                label = CODING.agent("packages", x, rev)
                if CODING.check("packages", x, rev, label):
                    decision.observe(str(n), x, label)
            result = decision.decide(PROBE, lambda: CODING.agent("packages", PROBE, rev))
            print(f"v{rev} | {len(contexts)} verified | "
                  f"{'automatic' if result.automatic else 'fallback':9} | {result.label:4} | "
                  f"{result.explanation.reason}")
    print(f"Saved {path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Reflex v0.2 | offline decision lab")
    parser.add_argument("--db", type=Path, default=Path(".private/reflex-demo.sqlite3"))
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("demo", help="replay two simulated package policies")
    bench = commands.add_parser("benchmark", help="score all four systems")
    bench.add_argument("--seeds", nargs="+", type=int, default=SEEDS)
    bench.add_argument("--output", type=Path, help="write JSON to a new file")
    commands.add_parser("stats", help="show persisted routing counters")
    inspect = commands.add_parser("inspect", help="show rule evidence")
    inspect.add_argument("name", nargs="?", default=NAME)
    inspect.add_argument("--all", action="store_true", help="include every rule")
    explain = commands.add_parser("explain", help="explain a decision on JSON features")
    explain.add_argument("name", nargs="?", default=NAME)
    explain.add_argument("features", nargs="?", type=json.loads, default=PROBE)
    args = parser.parse_args()
    if args.command == "benchmark":
        if len(set(args.seeds)) != len(args.seeds):
            parser.error("provide distinct seeds")
        if args.output and args.output.exists():
            parser.error("output already exists, choose a new path")
        report = benchmark(tuple(args.seeds))
        if args.output:
            with args.output.open("x") as out:
                json.dump(report, out, indent=2)
                out.write("\n")
        print("system    automatic/total   wrong    success    calls   mean prediction")
        for system, row in report["systems"].items():
            s = row["summary"]
            print(f"{system:8} {s['automatic']:6}/{s['total']}   {s['wrong']:5}    "
                  f"{s['success']:7.2%}   {s['calls']:6}   {s['measured']['mean_prediction_us']:.2f} us")
        return
    if args.command == "demo":
        args.db.parent.mkdir(exist_ok=True, parents=True)
        demo(args.db)
        return
    if not args.db.is_file():
        parser.error("database not found, run demo first or provide --db")
    with Reflex(args.db) as lab:
        if args.command == "stats":
            data = lab.stats()
        else:
            if args.name not in lab.names():
                parser.error(f"choose a decision from {lab.names()}")
            decision = lab.open(args.name)
            if args.command == "inspect":
                data = decision.inspect()
                data["rule_count"] = len(data["rules"])
                if not args.all:
                    data["rules"] = data["rules"][:3]
            else:
                data = asdict(decision.explain(args.features))
        print(json.dumps(data, indent=2))


if __name__ == "__main__":
    main()
