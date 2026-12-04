# Steps 1–4: learning walkthrough

This document explains the original order-store implementation, retained in `demo.py` and `checks.py`. The current CLI uses the shared JSON runner described in [ARCHITECTURE.md](docs/ARCHITECTURE.md). For steps 5–9, read [SCENARIOS.md](docs/SCENARIOS.md), [LOCAL_SETUP.md](docs/LOCAL_SETUP.md), [DEMO.md](docs/DEMO.md) and [RELEASE.md](docs/RELEASE.md). The full current suite has 57 standard-library tests and one additional pytest example.

Project root: `C:\Users\manas\Downloads\Projects_ML\Inference\AgentRehersal`. All paths below are relative to this root. Open the files in VS Code in the order below. These files are already implemented; you do not need to paste replacements.

## 1. Python and the environment

`setup_check.py` prints `sys.executable`, the absolute path of the Python interpreter executing the file. An **interpreter** is the program that runs Python code. `.venv` is a **virtual environment**, a project-specific Python environment that keeps future dependencies separate from other projects. `sys.prefix != sys.base_prefix` confirms that this interpreter is inside an environment. SQLite comes with Python.

`.vscode/settings.json` points VS Code at that interpreter, selects PowerShell, and enables unittest discovery. `.vscode/extensions.json` recommends the Python extensions. Explicit interpreter paths avoid needing to change PowerShell's execution policy. Using global Python is possible, but future package installations would be shared across projects.

## 2. The simulated order store: agent_rehearsal/store.py

- `Item` is a **dataclass**, a concise declaration of a record's fields. `frozen=True` prevents accidental edits to an in-memory item; actual workflow changes must go through database tools.
- `DEMO_ITEMS` is the synthetic **fixture**, the known starting data. Each run starts with Notebook, Desk lamp, and USB cable active. The cable quantity is two; quantities must be preserved.
- `create_store` creates a new file with `xb` (exclusive binary creation), which rejects an existing path. The SQL creates the table and inserts the seed. The combined order/item primary key uniquely identifies an item within an order. Database constraints reject invalid quantities and statuses.
- `read_items` reads every saved item through a fresh database connection and returns immutable records. Sorting makes reports repeatable. Reading all items lets the checker detect changes outside the target order too.
- `cancel_item` uses both `order_id` and `item_id` in its SQL `WHERE` clause, so only the requested item changes. The `?` placeholders bind values as data. If no matching item exists, it raises an error.
- `cancel_order` uses only `order_id`, cancelling every item in that order. This tool has a valid purpose; choosing it for an item-only request is the bug.
- `with connection` commits successful writes or rolls them back on error. `closing(...)` closes the connection afterward. A **commit** saves a transaction's changes so a later connection can read them.

Example: `cancel_item(path, "order-1001", "item-002")` changes the lamp's status and leaves the notebook and cable active. `cancel_order(path, "order-1001")` changes all three. SQLite makes these actual persisted writes. A dictionary would be simpler but would not demonstrate database transactions or reading saved effects.

## 3. The workflows and independent runs

In `agent_rehearsal/workflows.py`, `working` calls `cancel_item`; `overbroad` calls `cancel_order`; `no_change` returns without calling a tool. Every function returns the exact same `REPLY`. `WORKFLOWS` maps readable names to functions.

In `agent_rehearsal/demo.py`, `run_case` selects the function, creates its own database, reads the starting records, validates the request, executes the workflow, and reads the database again. Only then does it run the outcome checks. `Result` carries the observed reply, snapshots, database path, and violations. Its `passed` property is true only if no saved-state rules failed.

Independent databases prevent a broken workflow from corrupting the next workflow's starting point. Reusing a database and resetting it could also work, but a missed reset would contaminate the comparison. Scripted functions make this first demo deterministic and free; using a live model would introduce a separate question about how it chooses actions.

## 4. Declare the allowed change and detect failures

In `agent_rehearsal/checks.py`:

- `Violation` records the rule, order, item, field, expected value, and observed value for each failure.
- `expected_cancellation` first requires the requested item to exist and start active. It uses `replace` to construct the allowed final state: only the lamp's status becomes cancelled. Every other field stays equal to its starting value.
- `check_outcome` indexes expected and actual records by `(order_id, item_id)`, checks added or missing rows, then compares every field of each remaining row. A missing requested cancellation gets a specific rule; changes to other fields violate preservation rules. The checker does not inspect the workflow's name or use its reply to decide success.

The working workflow produces no violations. The overbroad workflow cancels the lamp as requested but also changes `item-001.status` and `item-003.status`. The no-change workflow leaves `item-002.status` active when cancelled was required. Changing a name or quantity also fails, even if statuses look right.

`render_result` in `demo.py` displays baseline, expected status, and saved status, followed by exact violations. Its reply-only check deliberately demonstrates why matching a success message is insufficient. The report's saved-state pass/fail comes from database checks.

`main` in `agent_rehearsal/__main__.py` parses the optional workflow name, creates a unique run directory, runs the selected workflows, prints reports, and returns exit code 1 if any saved-state check fails. An **exit code** is the number a command gives its caller; zero conventionally means success. `python -m agent_rehearsal` executes this package entry point.

`tests/test_rehearsal.py` uses Python's built-in `unittest`. Each test gets a temporary directory; mutation tests update real SQLite records and then verify that the checker detects the effects. The command test also verifies 0/1 exit codes. This requires no installation; a pytest example using this same engine belongs to the next phase.

## Trace one request yourself

1. Open `store.py` and locate the Desk lamp at `item-002`.
2. Open `workflows.py` and compare the SQL tool each workflow chooses.
3. Run `.\.venv\Scripts\python.exe -m agent_rehearsal` in the project terminal.
4. Find the identical reply in all three reports, then compare the saved statuses.
5. Read each failure: the overbroad case names the notebook and cable; the no-change case names the lamp.
6. Run `.\.venv\Scripts\python.exe -m unittest discover -s tests -v` and confirm all 57 current tests pass, including the original 17 tests.

You have reproduced a scope bug, checked the saved effects, and preserved regression tests that will catch the same failure again.
