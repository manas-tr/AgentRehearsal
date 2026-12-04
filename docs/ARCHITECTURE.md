# Architecture

The runner follows a fixed sequence: validate a fixture, seed a new store, read the baseline, execute a workflow, reopen the saved records, compare them with the expected state, and report the differences.

| Module | Responsibility |
| --- | --- |
| `scenario.py` | Validate JSON, compute expected final records, hash the canonical fixture |
| `domains.py` | Seed and read order/research stores; select built-in workflow functions |
| `store.py` | SQLite order records and item/order cancellation tools |
| `workflows.py` | Three deterministic order behaviors |
| `runner.py` | Separate case databases, repeated execution, exception handling, result object |
| `assertions.py` | Count records by identity and compare stored field values |
| `report.py` | Terminal, JSON and escaped HTML from one result model |
| `report.css` | Report typography, layout, mobile and print styles |
| `__main__.py` | CLI validation, output directory creation and exit codes |

`demo.py` and `checks.py` retain the original steps 1–4 API for the learning walkthrough and its regression tests. The release CLI and both domains use `runner.py` and `assertions.py`.

## Storage boundaries

Each call to `run_scenario` creates a unique case directory and database. All cases receive independent starting records. Only repeated calls inside a single case share a database. Every store operation closes its connection; writes commit before the runner opens a new connection for verification. This makes the saved records the source of truth.

The order primary key is `(order_id, item_id)`. Research snapshots omit the SQLite row ID and compare `(dataset_id, model_id, sample_id)` identities, retaining multiple rows under one identity so duplicates are visible. The generic comparator does not collapse duplicates into a dictionary value.

## Result and report contract

`RunResult` contains the scenario, workflow name, database path, UTC start time, baseline, final records, replies, failures and any execution error. `passed` requires no saved-state failures and no execution error. `reply_passed` compares every reply separately; a different reply does not turn a correct state into a state failure.

Each failure names its identity, rule, field, expected value and actual value. Count differences use `record_count`; single-record value differences use `field_value`. A count failure already invalidates an identity, so conflicting values within duplicate rows are shown in the complete snapshots rather than compared as one row.

JSON reports have `report_version: 1`. Their database paths are relative to the report directory, so a report folder remains usable when copied. HTML escapes fixture values, replies and error messages. Its stylesheet is embedded, its content security policy disallows scripts and external resources, and native `<details>` elements expose complete snapshots without JavaScript.

## Failure handling

The CLI returns 0 for passing saved-state checks, 1 for a workflow/check failure, and 2 for configuration or output-path errors. A workflow that commits the right change and then raises still fails. If its table is removed or unreadable, the runner reports the read failure and cannot return a passing result.

Fixture errors are rejected before creating output. New report files use exclusive creation to avoid replacing earlier evidence. A report-write error can leave a partially written run directory; retain it for diagnosis and rerun to get a new directory.

## Extending the tool

A new fixture within an existing schema needs no engine changes. A new domain needs a validated schema, identity fields, seed function and snapshot reader. It can reuse the runner, comparator and report data model. The current HTML summary has order and research-specific labels; a new domain should add an appropriate summary view.

The local runner has no async scheduling, timeout enforcement, rollback of an entire workflow or OS sandbox. It does not connect to real accounts or evaluate model tool choice.

## Web requests

`api/run.py` exposes the fixed workflow catalog through GET and accepts case data through POST. `agent_rehearsal/web.py` validates public request limits, runs the same engine inside a temporary directory, and returns the report plus a ZIP download. The archive contains the input, complete reports and SQLite files. The temporary directory is removed before returning.

The web frontend uses DOM text nodes to display case values. It does not insert user text as HTML. Editing a case or changing a workflow clears old results and downloads. Requests are limited to the built-in functions; the callable API remains a trusted local interface.

The Vercel function has a ten-second platform duration limit. The browser gives a request twenty seconds before displaying a timeout, allowing for startup and transport. There is no persistent database or run history on the server.
