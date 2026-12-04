"""Use the same runner from an existing pytest suite."""

from pathlib import Path

from agent_rehearsal import load_scenario, run_scenario
from agent_rehearsal.store import cancel_item

SCENARIO = Path(__file__).resolve().parents[1] / "agent_rehearsal/scenarios/cancel-item.json"


def my_workflow(database: Path, inputs: dict) -> str:
    # Replace this call with your local adapter, using only this test database.
    cancel_item(database, inputs["order_id"], inputs["item_id"])
    return "I cancelled that item."


def test_requested_item_only(tmp_path):
    result = run_scenario(load_scenario(SCENARIO), my_workflow, tmp_path)
    result.assert_passed()
