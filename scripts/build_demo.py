"""Save reproducible example reports and an actual command transcript."""

import argparse
from html import escape
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agent_rehearsal.__main__ import bundled_scenario
from agent_rehearsal.domains import workflow_names
from agent_rehearsal.report import write_reports
from agent_rehearsal.runner import run_scenario


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=ROOT / "reports/demo-0.1.0")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    for domain in ("orders", "research"):
        directory = args.output / domain
        scenario = bundled_scenario(domain)
        results = [run_scenario(scenario, name, directory) for name in workflow_names(domain)]
        if [r.passed for r in results] != [True, False, False]:
            raise RuntimeError(f"Unexpected {domain} outcomes")
        write_reports(results, directory)
        # The public text uses relative paths; local CLI output retains full paths.
        report = directory / "report.txt"
        report.write_text(report.read_text(encoding="utf-8").replace(str(ROOT), "[project]"), encoding="utf-8")
    commands = []
    for workflow, expected in (("working", 0), ("overbroad", 1)):
        command = [sys.executable, "-m", "agent_rehearsal", "demo", "--workflow", workflow]
        completed = subprocess.run(command, cwd=ROOT, text=True, capture_output=True)
        if completed.returncode != expected:
            raise RuntimeError(completed.stderr or "Unexpected command outcome")
        commands.append({"command": f"python -m agent_rehearsal demo --workflow {workflow}",
                         "exit_code": completed.returncode,
                         "stdout": completed.stdout.replace(str(ROOT), "[project]"), "stderr": completed.stderr})
    (args.output / "commands.json").write_text(json.dumps(commands, indent=2) + "\n", encoding="utf-8")
    blocks = []
    for entry in commands:
        shown = [line for line in entry["stdout"].splitlines() if line.startswith(("===", "Reply:", "Reply-only", "Saved-state", "  FAIL"))]
        blocks.append("$ " + entry["command"] + "\n\n" + "\n".join(shown) + f"\n\nExit code: {entry['exit_code']}")
    terminal = '<!doctype html><html lang="en"><meta charset="utf-8"><title>Release check | Agent Rehearsal</title><style>body{background:#112b26;color:#ecf2e9;margin:0;padding:44px;font:19px/1.6 Consolas,monospace}h1{font:32px system-ui;margin:0 0 12px}p{font:16px system-ui;color:#bdd5c5}pre{white-space:pre-wrap;padding:22px;border:1px solid #527264;border-radius:8px}</style><h1>Fail the check when saved state is wrong</h1><p>Selected lines from executed commands. Complete output is saved in commands.json.</p>'
    terminal += ''.join('<pre>' + escape(block) + '</pre>' for block in blocks) + '</html>'
    (args.output / "terminal.html").write_text(terminal, encoding="utf-8")
    print(f"Saved reports and command evidence to {args.output}")


if __name__ == "__main__":
    main()
