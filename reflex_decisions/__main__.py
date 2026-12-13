"""Reflex offline CLI."""
import argparse
from dataclasses import asdict
import json
import os
from pathlib import Path
import sys

from . import Reflex, __version__
from .demo import NAME, demo, inputs


def report_table(data):
    print("Synthetic workflows     auto / total   wrong   audited   net saved   success")
    for system, result in data["workflows"].items():
        c = result["summary"]
        print(f'{system:21} {c["automatic"]:6}/{c["total"]:<6} {c["wrong"]:6} '
              f'{c["audits"]:9} {c["net"]:11.2%} {c["success"]:9.2%}')
    print("\nOnline hidden exception    wrong / total  (per seed)")
    for r in data["online"]:
        if r["case"] == "hidden" and r["system"] in ("r3", "v1_off", "v1"):
            print(f'{r["system"]:9}  {r["seed"]:7} {r["wrong"]:10}/{r["total"]}')


def main():
    parser = argparse.ArgumentParser(description="Reflex | local decision runtime")
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)
    show = commands.add_parser("demo", help="simulate an agent, an exception and a policy change")
    show.add_argument("--db", type=Path, help="persist in a new SQLite file")
    show.add_argument("--plain", "--non-interactive", action="store_true", help="disable ANSI")
    bench = commands.add_parser("benchmark", help="run paired synthetic workloads")
    bench.add_argument("--dev", action="store_true", help="use development seeds")
    bench.add_argument("--output", type=Path, help="write full JSON to a new file")
    for name, help_text in (("stats", "show per-decision economics"),
                            ("inspect", "list active and retired rules"),
                            ("audit", "show audit history and recovery events"),
                            ("explain", "explain a proposal for a JSON input")):
        cmd = commands.add_parser(name, help=help_text)
        cmd.add_argument("--db", type=Path, required=True)
        if name != "stats":
            cmd.add_argument("name", nargs="?", default=NAME)
        if name == "explain":
            cmd.add_argument("features", nargs="?", type=json.loads, default=inputs("11110"))
    args = parser.parse_args()
    try:
        if args.command == "demo":
            color = sys.stdout.isatty() and not args.plain and "NO_COLOR" not in os.environ
            print(demo(args.db or ":memory:", color=color))
        elif args.command == "benchmark":
            from .benchmark import DEV, FINAL, benchmark
            if args.output and args.output.exists():
                parser.error("output already exists")
            data = benchmark(DEV if args.dev else FINAL)
            if args.output:
                with args.output.open("x", encoding="utf-8") as out:
                    json.dump(data, out, indent=2)
                    out.write("\n")
            report_table(data)
        else:
            if not args.db.is_file():
                parser.error("database not found")
            with Reflex(args.db) as lab:
                if args.command == "stats":
                    data = lab.stats()
                else:
                    d = lab.open(args.name)
                    if args.command == "explain":
                        data = asdict(d.explain(args.features))
                    else:
                        data = d.inspect() if args.command == "inspect" else d.history()
                print(json.dumps(data, indent=2))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
