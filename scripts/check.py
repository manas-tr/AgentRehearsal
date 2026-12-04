"""Run the offline regression suite; add --pytest for the integration example."""

import argparse
import os
from pathlib import Path
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pytest", action="store_true")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    environment = dict(os.environ, PYTEST_DISABLE_PLUGIN_AUTOLOAD="1")
    command = [sys.executable, "-m", "pytest", "-q"] if args.pytest else [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"]
    return subprocess.call(command, cwd=root, env=environment)


if __name__ == "__main__":
    raise SystemExit(main())
