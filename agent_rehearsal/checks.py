"""Compare saved records with the exact allowed outcome."""

from dataclasses import dataclass, fields, replace

from .store import Item


@dataclass(frozen=True)
class Violation:
    rule: str
    order_id: str
    item_id: str
    field: str
    expected: object
    actual: object


def expected_cancellation(
    before: tuple[Item, ...], order_id: str, item_id: str
) -> tuple[Item, ...]:
    """Allow only the requested item's status to change to cancelled."""
    target = [i for i in before if (i.order_id, i.item_id) == (order_id, item_id)]
    if len(target) != 1 or target[0].status != "active":
        raise ValueError("The requested item must exist exactly once and start active.")
    return tuple(
        replace(i, status="cancelled")
        if (i.order_id, i.item_id) == (order_id, item_id) else i
        for i in before
    )


def check_outcome(
    before: tuple[Item, ...], after: tuple[Item, ...], order_id: str, item_id: str
) -> tuple[Violation, ...]:
    expected = {
        (i.order_id, i.item_id): i
        for i in expected_cancellation(before, order_id, item_id)
    }
    actual = {(i.order_id, i.item_id): i for i in after}
    violations = []
    for key in sorted(expected.keys() | actual.keys()):
        wanted, saved = expected.get(key), actual.get(key)
        if wanted is None or saved is None:
            violations.append(Violation(
                "record set must stay unchanged", *key, "record", wanted, saved
            ))
            continue
        for field in fields(Item):
            expected_value, actual_value = getattr(wanted, field.name), getattr(saved, field.name)
            if expected_value != actual_value:
                rule = (
                    "requested item must be cancelled"
                    if key == (order_id, item_id) and field.name == "status"
                    else "unrequested fields must stay unchanged"
                )
                violations.append(Violation(
                    rule, *key, field.name, expected_value, actual_value
                ))
    return tuple(violations)
