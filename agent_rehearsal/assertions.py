"""Compare complete record sets without hiding duplicates."""

from collections import defaultdict
from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class Failure:
    rule: str
    key: dict[str, str]
    field: str
    expected: Any
    actual: Any

    def to_dict(self) -> dict:
        return asdict(self)


def compare_records(expected: list[dict], actual: list[dict], keys: tuple[str, ...]) -> list[Failure]:
    """Require exact record counts and values for every declared identity."""
    groups = []
    for records in (expected, actual):
        grouped = defaultdict(list)
        for record in records:
            grouped[tuple(record[k] for k in keys)].append(record)
        groups.append(grouped)
    wanted_groups, saved_groups = groups
    failures = []
    for identity in sorted(wanted_groups.keys() | saved_groups.keys()):
        key = dict(zip(keys, identity))
        wanted, saved = wanted_groups[identity], saved_groups[identity]
        if len(wanted) != len(saved):
            failures.append(Failure("record_count", key, "record_count", len(wanted), len(saved)))
        if len(wanted) == len(saved) == 1:
            for field in sorted(wanted[0].keys() | saved[0].keys()):
                if wanted[0].get(field) != saved[0].get(field):
                    failures.append(Failure("field_value", key, field, wanted[0].get(field), saved[0].get(field)))
    return failures
