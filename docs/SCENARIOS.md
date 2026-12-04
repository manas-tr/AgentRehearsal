# Scenario format

Start with `agent_rehearsal/scenarios/cancel-item.json`. A fixture is a description of starting data, a request and its permitted effects. It contains no executable code.

| Field | Meaning |
| --- | --- |
| `schema_version` | Integer `1` for this release |
| `name` | Human-readable case name |
| `domain` | `orders` or `research` |
| `initial_state` | Complete records to seed into a new SQLite store |
| `input` | Values supplied to the workflow |
| `expected_effects.updates` | Existing record keys and the fields allowed to change |
| `expected_effects.inserts` | Complete new records expected after execution |
| `expected_reply` | Reply used only by the separate reply comparison |
| `repeat` | Number of calls against the same case database, from 1 to 10 |

All top-level fields are required. Unknown properties, wrong types, empty strings, duplicate JSON properties, duplicate initial identities and ambiguous updates are rejected. Initial order quantities must be positive integers and statuses must be `active` or `cancelled`. The requested order item must exist and start active. Updates cannot change identity fields or name a missing record. Inserts must introduce new identities. Deletions are not a supported expected effect in version 1.

The checker builds the expected final state by applying updates and inserts to a copy of the starting records. Every unspecified field and record is preserved. Extra rows, missing rows, repeated identities and field mismatches fail. Reordering rows alone does not fail.

## Add an order case without editing Python

Copy `agent_rehearsal/scenarios/cancel-item.json` to `examples/cancel-cable.json`. Change `name`, set `input.item_id` to `item-003`, and set the update's `key.item_id` to `item-003`. Leave the seed and other fields unchanged.

```powershell
.\.venv\Scripts\python.exe -m agent_rehearsal run examples\cancel-cable.json --workflow working
```

Expected: the cable is cancelled, the lamp and notebook remain active, and the command exits 0. Run the same fixture with `--workflow overbroad` to reproduce the scope bug. The report will identify the lamp and notebook as unintended changes.

## Research resume

`resume-evaluation.json` supplies the dataset, model and three sample result labels. One result is already stored. Two more inserts are expected, and `repeat: 2` calls the workflow twice against the same database. A correct implementation skips stored sample identities both times. The report still expects one record per identity after both calls.

The store deliberately permits duplicate result identities so the fixture can demonstrate the duplicate-write bug. The working resume performs an existence check followed by an insert in one local transaction. This is a synchronous example, not a guarantee for concurrent writers.

## Custom workflows

```python
from pathlib import Path
from agent_rehearsal import load_scenario, run_scenario
from agent_rehearsal.store import cancel_item

def workflow(database: Path, inputs: dict) -> str:
    cancel_item(database, inputs["order_id"], inputs["item_id"])
    return "I cancelled that item."

result = run_scenario(load_scenario("examples/cancel-cable.json"), workflow, Path("runs"))
result.assert_passed()
```

The workflow receives only its newly created database path and a fresh copy of the input dictionary. It must return a string. Exceptions are recorded as execution failures, and the runner still attempts to read the final records. `assert_passed()` raises `AssertionError` with the specific records and fields that failed.

Use test-only resources. The function executes in the current Python process and can access anything that process can access; database separation is not an operating-system sandbox. There is no arbitrary module loading from JSON and no CLI option for executing code from an untrusted fixture.
