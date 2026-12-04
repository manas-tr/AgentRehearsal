"""Verify a fresh copy and installed wheel with networking blocked."""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--wheelhouse", type=Path, default=ROOT / "wheelhouse")
    args = parser.parse_args()
    wheelhouse = args.wheelhouse.resolve()
    if not wheelhouse.is_dir():
        parser.error("Download the dependencies to wheelhouse first; see docs/LOCAL_SETUP.md")
    work = ROOT / ".release-work"
    work.mkdir(exist_ok=True)
    temporary = Path(tempfile.mkdtemp(prefix="verify-", dir=work))
    fresh = temporary / "source"
    shutil.copytree(ROOT, fresh, ignore=shutil.ignore_patterns(
        ".git", ".venv", ".release-work", ".recording", "__pycache__", ".pytest_cache",
        "*.egg-info", "runs", "build", "dist", "wheelhouse", "node_modules", "reports", "public", ".vercel", "local-scenarios"))
    logs, checks = [], []
    environment = dict(os.environ, PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", PIP_NO_INDEX="1", PYTHONIOENCODING="utf-8")

    def run(label, command, cwd=fresh, expected=0):
        completed = subprocess.run([str(part) for part in command], cwd=cwd, env=environment,
                                   capture_output=True, text=True, encoding="utf-8", timeout=240)
        output = completed.stdout + completed.stderr
        for path, replacement in ((str(temporary), "[fresh-copy]"), (str(ROOT), "[project]")):
            output = output.replace(path, replacement)
        logs.append(f"=== {label} ===\n{output}\nExit: {completed.returncode}; expected: {expected}\n")
        checks.append({"check": label, "exit_code": completed.returncode, "expected_exit_code": expected,
                       "passed": completed.returncode == expected})
        print(f"{label}: {'PASS' if completed.returncode == expected else 'FAIL'}", flush=True)
        if completed.returncode != expected:
            raise RuntimeError(f"{label} failed:\n{output}")
        return completed.stdout

    reports = ROOT / "reports"
    reports.mkdir(exist_ok=True)
    try:
        run("Create fresh virtual environment", [sys.executable, "-m", "venv", fresh / ".venv"])
        python = fresh / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        run("Install cached test and build dependencies", [python, "-m", "pip", "install", "--no-index", "--find-links", wheelhouse,
            "-r", fresh / "requirements-test.txt", "setuptools==78.1.0", "wheel==0.44.0"])
        guard = temporary / "network-guard"
        guard.mkdir()
        (guard / "sitecustomize.py").write_text(
            "import socket\ndef blocked(*args, **kwargs):\n    raise RuntimeError('Network disabled for release verification')\n"
            "socket.socket.connect = blocked\nsocket.socket.connect_ex = blocked\nsocket.create_connection = blocked\n", encoding="utf-8")
        environment["PYTHONPATH"] = str(guard)
        run("Network guard is active", [python, "-c",
            "import socket\ntry: socket.create_connection(('127.0.0.1', 9))\nexcept RuntimeError: print('Blocked as expected')\nelse: raise SystemExit(1)"])
        run("Fresh-copy standard-library tests", [python, "scripts/check.py"])
        run("Fresh-copy pytest integration", [python, "scripts/check.py", "--pytest"])
        dist = ROOT / "dist"
        dist.mkdir(exist_ok=True)
        run("Build installable wheel offline", [python, "-m", "pip", "wheel", ".", "--no-deps", "--no-build-isolation", "--no-index", "--wheel-dir", dist])
        wheel = dist / "agent_rehearsal-0.1.1-py3-none-any.whl"
        run("Install wheel offline", [python, "-m", "pip", "install", "--no-index", "--no-deps", wheel])
        outside = temporary / "outside-source"
        outside.mkdir()
        run("Installed import outside source tree", [python, "-c",
            "import agent_rehearsal; from pathlib import Path; p=Path(agent_rehearsal.__file__); print(p); assert 'site-packages' in str(p)"], cwd=outside)
        console = python.parent / ("agent-rehearsal.exe" if os.name == "nt" else "agent-rehearsal")
        run("Installed console entry point", [console, "--version"], cwd=outside)
        for domain, workflows in (("orders", ("working", "overbroad", "no-change")),
                                  ("research", ("resume", "duplicate", "wrong-provenance"))):
            for index, workflow in enumerate(workflows):
                run(f"Installed {domain}/{workflow}", [python, "-m", "agent_rehearsal", "demo", "--domain", domain, "--workflow", workflow],
                    cwd=outside, expected=0 if index == 0 else 1)
        run("Installed JSON scenario command", [python, "-m", "agent_rehearsal", "run", fresh / "agent_rehearsal/scenarios/cancel-item.json", "--workflow", "working"], cwd=outside)
        run("Malformed scenario exits two", [python, "-m", "agent_rehearsal", "run", "missing.json"], cwd=outside, expected=2)
    finally:
        (reports / "release-checks.txt").write_text("\n".join(logs), encoding="utf-8")
        record = {"version": "0.1.1", "verified_at": datetime.now(timezone.utc).isoformat(),
                  "platform": platform.platform(), "python": platform.python_version(),
                  "network_blocked_during_tests_and_demo": any(c["check"] == "Network guard is active" and c["passed"] for c in checks),
                  "passed": len(checks) == 17 and all(c["passed"] for c in checks), "checks": checks}
        (reports / "release.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print("Release verification complete. Evidence: reports/release.json")


if __name__ == "__main__":
    main()
