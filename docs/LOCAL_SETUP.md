# Local setup

Use Python 3.11 or newer. Windows commands below assume PowerShell opened in `C:\Users\manas\Downloads\Projects_ML\Inference\AgentRehersal`. On another machine, use its actual checkout directory.

## Run without downloading dependencies

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe setup_check.py
.\.venv\Scripts\python.exe -m agent_rehearsal demo
.\.venv\Scripts\python.exe scripts\check.py
```

The core uses the standard library. The order demo intentionally exits 1 because two of its three workflows are broken. The standard-library suite runs 57 tests and should exit 0. No environment activation is required.

Open the folder in VS Code. Press Ctrl+Shift+P, choose **Python: Select Interpreter**, and select `.venv\Scripts\python.exe`. Run `setup_check.py` to see the full interpreter path. A virtual environment keeps this project's optional packages separate from other projects.

## Add pytest

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-test.txt
.\.venv\Scripts\python.exe scripts\check.py --pytest
```

The pytest run includes the same 57 tests and one callable-workflow example: 58 tests total. `check.py` disables automatic loading of unrelated pytest plugins so packages from other projects cannot affect the check. This first installation needs internet; later test runs do not.

## Prepare an offline dependency cache

While online, from the project root:

```powershell
.\.venv\Scripts\python.exe -m pip download -r requirements-test.txt setuptools==78.1.0 wheel==0.44.0 --dest wheelhouse --only-binary=:all:
```

Then install offline:

```powershell
.\.venv\Scripts\python.exe -m pip install --no-index --find-links wheelhouse -r requirements-test.txt
```

The Windows cache includes colorama. When preparing a cache for another operating system, run the download command there so environment markers are evaluated for that system. Keep the cache private to the local installation; it is ignored by Git and excluded from the source archive.

## Verify a fresh installation

```powershell
.\.venv\Scripts\python.exe scripts\verify_release.py --wheelhouse wheelhouse
```

The verifier copies source into a new directory under `.release-work`, creates a new environment, installs cached packages, blocks Python socket connections, runs both test suites, builds and installs a wheel, and checks the installed CLI outside the source tree. It runs all six domain/workflow combinations and checks exit codes 0, 1 and 2. Output is retained in `reports/release.json` and `reports/release-checks.txt`. The working directory is retained for inspection and is not included in the source release.

The installed package can be used from any directory. Its default output is `runs/` under the current directory, which must be writable. The wheel includes both scenario files and the report stylesheet.

## Other operating systems

```sh
python3 -m venv .venv
.venv/bin/python -m agent_rehearsal demo
.venv/bin/python scripts/check.py
```

These commands use portable Python APIs, but this release was verified on Windows only. Recreate `.venv` when moving a project between machines.

## Errors

- If `python` is unavailable on Windows, try `py -3 --version` and `py -3 -m venv .venv`.
- If the module cannot be imported, verify that the terminal is in the repository root and contains the `agent_rehearsal` directory.
- If an HTML report looks unchanged, open the path printed by the latest invocation; each invocation saves a new report.
- If a JSON fixture fails, the command prints a configuration error and exits 2. Correct the named field before retrying.
- For troubleshooting, share the command, complete error output, `Get-Location` and output from `setup_check.py`.
