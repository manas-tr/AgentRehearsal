"""Command-line entry point for scenarios and bundled demonstrations."""

import argparse
from importlib.resources import as_file, files
from pathlib import Path
import sys
import tempfile

from .domains import workflow_names
from .report import text_report, write_reports
from .runner import run_scenario
from .scenario import load_scenario


def bundled_scenario(domain: str):
    filename = "cancel-item.json" if domain == "orders" else "resume-evaluation.json"
    with as_file(files("agent_rehearsal").joinpath("scenarios", filename)) as path:
        return load_scenario(path)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check the saved effects of a local workflow.")
    parser.add_argument("--version", action="version", version="Agent Rehearsal 0.1.1")
    parser.add_argument("--workflow", default="all", help="legacy shorthand for the order demo")
    parser.add_argument("--output", type=Path, default=Path("runs"))
    commands = parser.add_subparsers(dest="command")
    demo = commands.add_parser("demo", help="run a bundled demonstration")
    demo.add_argument("--domain", choices=("orders", "research"), default="orders")
    run = commands.add_parser("run", help="run a JSON scenario")
    run.add_argument("scenario", type=Path)
    for command in (demo, run):
        command.add_argument("--workflow", default="all")
        command.add_argument("--output", type=Path, default=Path("runs"))
    args = parser.parse_args(argv)
    try:
        scenario = load_scenario(args.scenario) if args.command == "run" else bundled_scenario(getattr(args, "domain", "orders"))
        names = workflow_names(scenario.domain) if args.workflow == "all" else (args.workflow,)
        if any(name not in workflow_names(scenario.domain) for name in names):
            raise ValueError(f"Choose a {scenario.domain} workflow: {', '.join(workflow_names(scenario.domain))}")
        args.output.mkdir(parents=True, exist_ok=True)
        directory = Path(tempfile.mkdtemp(prefix="rehearsal-", dir=args.output)).resolve()
        results = [run_scenario(scenario, name, directory) for name in names]
        write_reports(results, directory)
        print(text_report(results))
        print(f"\nHTML report: {directory / 'report.html'}")
        print(f"JSON report: {directory / 'report.json'}")
        return 0 if all(result.passed for result in results) else 1
    except (ValueError, OSError) as error:
        print(f"Configuration error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
