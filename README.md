# Agent Rehearsal

A test tool for workflows that write to a database. Define the starting records and expected changes in JSON, run the workflow, and compare the saved records. Use it to reproduce a bad write and keep a regression test for the fix.

[We're Live! ](https://agentrehearsal.vercel.app/) | [Local setup](docs/LOCAL_SETUP.md) | [Deploy on Vercel](docs/DEPLOYMENT.md) | [Python example](examples/test_order_workflow.py)

The web interface runs the included order and research workflows. The Python package also accepts your own workflow functions. Both use the same runner and checks.

![Agent Rehearsal web runner](docs/screenshots/web-runner.png)

## What it does

- Reads JSON cases containing starting records, workflow input and expected updates or inserts.
- Creates a separate SQLite database for each workflow.
- Reports missing changes, unintended changes, deleted records and duplicate results.
- Compares all fields in the adapter's schema, including fields that should remain unchanged.
- Produces text, JSON and HTML reports, with SQLite files for inspection.
- Raises test assertions and returns nonzero exit codes when checks fail.

The runner uses Python's standard library. The web interface uses HTML, CSS and JavaScript. There are no model calls or paid API dependencies.

## Run locally

Requires Python 3.11 or newer. Open PowerShell in the repository:

```powershell
python -m venv .venv
..venvScriptspython.exe scriptsserve_web.py
```

Skip the first command if `.venv` already exists. Open [localhost:8080](http://127.0.0.1:8080). Choose a scenario and workflow, then select **Run checks**. Expand **Edit scenario JSON** to change the case. Download the run to keep the input, reports and databases.

The command-line version works without a browser:

```powershell
..venvScriptspython.exe -m agent_rehearsal demo
..venvScriptspython.exe -m agent_rehearsal run agent_rehearsalscenarioscancel-item.json --workflow working
```

The comparison includes two broken workflows, so `demo` reports one pass and two failures and exits 1. A passing check exits 0. Invalid input exits 2. Local command runs are retained under `runs/`; existing runs are not overwritten.

On Linux or macOS, use `.venv/bin/python`. Install the package with `python -m pip install .` to use the `agent-rehearsal` command from another directory.

## Native Windows setup

```powershell
powershell -ExecutionPolicy Bypass -File .scriptssetup.ps1 -WithTests
```

This creates the environment if needed and installs the pinned test dependencies. In VS Code, select `.venvScriptspython.exe` through **Python: Select Interpreter**. Activation is optional. Offline setup is described in [LOCAL_SETUP.md](docs/LOCAL_SETUP.md).

## Public web version

The repository includes a Vercel configuration and Python request handler. The frontend build only copies four static files; it does not install a JavaScript framework.

The server accepts JSON and a selection of the included workflows. It creates temporary databases, runs the checks, returns the results and a download archive, then removes the temporary files. There is no saved account history or shared database. The public endpoint limits request size, record counts and repeated executions. It never imports or executes submitted Python code.

Use Vercel's **Hobby** plan for this personal project. Its free allowance has usage limits; it is not an unlimited hosting plan. No paid database, custom domain or paid integration is needed. [Deployment instructions and current plan references](docs/DEPLOYMENT.md).

## Order cancellation and research results

The order contains a Notebook, Desk lamp and USB cable. The customer asks to cancel the Desk lamp. All three workflows return the same reply. The working version cancels the lamp, the overbroad version cancels every item, and the no-change version leaves every item active.

The research case starts with one completed sample and resumes an evaluation twice. It checks that each sample has one result and retains its dataset and model identifiers. The broken versions duplicate results or use the wrong model identifier. The result labels are synthetic; this case does not measure model accuracy.

```powershell
..venvScriptspython.exe -m agent_rehearsal demo --domain research
```

The [recorded example](docs/demo/agent-rehearsal-demo.mp4) shows the original order and research reports. New runs can be made in the web interface or CLI.

## Architecture

```mermaid
flowchart LR
    I[JSON case] --> V[Validate input]
    V --> S[New SQLite store]
    S --> W[Workflow]
    W --> D[(Saved records)]
    V --> E[Expected records]
    D --> C[Record comparison]
    E --> C
    C --> R[Report and test result]
```

Both domains use `runner.py` and `assertions.py`. The adapter supplies record identities, seeding and snapshot reads. A new case within a supported schema needs only a JSON file. A new storage system needs an adapter. See [ARCHITECTURE.md](docs/ARCHITECTURE.md).

### Checks

`expected_effects.updates` lists permitted field changes. `expected_effects.inserts` lists expected new records. All other records and fields must stay unchanged. The checker compares record counts before values, so duplicates are not hidden by dictionary indexing.

Workflow errors fail the run even if the requested write was committed. Reply matching is reported separately and does not determine whether the saved records pass.

### Use in pytest

```python
from agent_rehearsal import load_scenario, run_scenario

def test_cancellation(tmp_path):
    case = load_scenario("agent_rehearsal/scenarios/cancel-item.json")
    result = run_scenario(case, "working", tmp_path)
    result.assert_passed()
```

Replace `"working"` with your function to test a local workflow. It receives the test database path and a copy of the input. [Complete example](examples/test_order_workflow.py) · [Case format](docs/SCENARIOS.md).

## Verification

```powershell
..venvScriptspython.exe scriptscheck.py
..venvScriptspython.exe scriptscheck.py --pytest
```

The standard-library suite has 57 tests. Pytest adds the integration example for 58 total. Tests cover database writes, preserved fields, duplicates, fixture validation, execution errors, HTTP responses, request limits, temporary-file cleanup and concurrent request isolation.

Release checks also install a wheel into a fresh environment and run it outside the source tree with Python network connections blocked. Evidence is in [release.json](reports/release.json) and [release-checks.txt](reports/release-checks.txt). Web checks and screenshots are recorded in [web-checks.json](reports/web-checks.json).

## Results and limits

| Case | Passing workflow | Detected failures |
| --- | --- | --- |
| Cancel one item | `working` | Two extra cancellations; one missing cancellation |
| Resume an evaluation | `resume` | Duplicate results; missing and incorrect result identities |

These are results for the supplied cases, not a general accuracy benchmark. No outside engineer trial has been conducted. Local checks do not establish that a deployment has succeeded; the first Vercel build and deployed smoke test still need to pass.

Checks cover only the fields and records exposed by the adapter. The runner does not evaluate model tool choice, undo external writes or sandbox custom Python functions. Custom functions belong in a trusted local test environment. The web endpoint only runs the included functions.

The local runner is synchronous. Persistent user history, concurrent database writers and crash recovery are not implemented. Use sample data in the public runner; cases are sent to the hosting server for execution.

## Troubleshooting and data

- **Demo exits 1:** expected when broken workflows are selected. The regression suite should exit 0.
- **Configuration exits 2:** check the error, JSON field names and selected workflow.
- **Web runner unavailable:** check the browser error and server logs. On Vercel, verify that `/api/run` returns the scenario list.
- **Module not found:** run from the repository root or install the package into the interpreter you use.
- **No pytest:** run the standard-library suite or install `requirements-test.txt`.
- **Port in use:** run `scripts/serve_web.py --port 8081`.
- **Growing run directory:** remove completed local runs you no longer need. Web requests do not retain their temporary databases.

Project code is MIT licensed. [Third-party notices](THIRD_PARTY_NOTICES.md). Keep environments, caches and private cases out of Git. The SQLite files in the example reports contain only synthetic data. [Release checklist](docs/RELEASE.md).
