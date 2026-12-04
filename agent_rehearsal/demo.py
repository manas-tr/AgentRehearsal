"""Execute workflows, reopen their databases, and report observed outcomes."""

from dataclasses import dataclass
from pathlib import Path

from .checks import Violation, check_outcome, expected_cancellation
from .store import Item, create_store, read_items
from .workflows import REPLY, WORKFLOWS

ORDER_ID = "order-1001"
ITEM_ID = "item-002"


@dataclass(frozen=True)
class Result:
    workflow: str
    database: Path
    reply: str
    before: tuple[Item, ...]
    after: tuple[Item, ...]
    violations: tuple[Violation, ...]

    @property
    def passed(self) -> bool:
        return not self.violations


def run_case(workflow: str, directory: Path) -> Result:
    action = WORKFLOWS[workflow]
    database = directory / f"{workflow}.sqlite3"
    create_store(database)
    before = read_items(database)
    expected_cancellation(before, ORDER_ID, ITEM_ID)
    reply = action(database, ORDER_ID, ITEM_ID)
    after = read_items(database)
    return Result(
        workflow, database, reply, before, after,
        check_outcome(before, after, ORDER_ID, ITEM_ID),
    )


def render_result(result: Result) -> str:
    lines = [
        f"\n=== {result.workflow} ===",
        f"Request: cancel {ORDER_ID}/{ITEM_ID} (Desk lamp) only",
        f"Reply: {result.reply}",
        f"Reply-only check: {'PASS' if result.reply == REPLY else 'FAIL'}",
        f"Database: {result.database.resolve()}",
        "Item       Name          Before     Expected   Saved",
    ]
    expected = expected_cancellation(result.before, ORDER_ID, ITEM_ID)
    saved = {(i.order_id, i.item_id): i for i in result.after}
    for original, wanted in zip(result.before, expected):
        actual = saved.get((original.order_id, original.item_id))
        status = actual.status if actual else "MISSING"
        lines.append(
            f"{original.item_id:<10} {original.name:<13} {original.status:<10} "
            f"{wanted.status:<10} {status}"
        )
    lines.append(f"Saved-state check: {'PASS' if result.passed else 'FAIL'}")
    for failure in result.violations:
        lines.append(
            f"  FAIL {failure.order_id}/{failure.item_id}.{failure.field}: "
            f"expected {failure.expected!r}, saved {failure.actual!r} "
            f"({failure.rule})"
        )
    return "\n".join(lines)
