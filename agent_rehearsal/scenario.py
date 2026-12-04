"""Strict, versioned JSON scenarios with explicit allowed effects."""

from copy import deepcopy
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path

SCHEMAS = {
    "orders": {"order_id": str, "item_id": str, "name": str, "quantity": int, "status": str},
    "research": {"dataset_id": str, "model_id": str, "sample_id": str, "result": str},
}
KEYS = {"orders": ("order_id", "item_id"), "research": ("dataset_id", "model_id", "sample_id")}


def exact_keys(value: object, names: set[str], label: str) -> None:
    if not isinstance(value, dict) or set(value) != names:
        raise ValueError(f"{label} must contain exactly: {', '.join(sorted(names))}")


def validate_record(record: object, domain: str, label: str, partial: bool = False) -> None:
    schema = SCHEMAS[domain]
    if not isinstance(record, dict) or not record or not set(record) <= set(schema):
        raise ValueError(f"{label} has missing or unknown fields")
    if not partial and set(record) != set(schema):
        raise ValueError(f"{label} must contain all fields: {', '.join(schema)}")
    for name, value in record.items():
        if type(value) is not schema[name] or (isinstance(value, str) and not value.strip()):
            raise ValueError(f"{label}.{name} has an invalid type or empty value")
    if "quantity" in record and record["quantity"] <= 0:
        raise ValueError(f"{label}.quantity must be positive")
    if "status" in record and record["status"] not in ("active", "cancelled"):
        raise ValueError(f"{label}.status must be active or cancelled")


@dataclass(frozen=True)
class Scenario:
    name: str
    domain: str
    initial_state: list[dict]
    workflow_input: dict
    expected_state: list[dict]
    reply: str
    repeat: int
    source: str
    sha256: str

    @property
    def keys(self) -> tuple[str, ...]:
        return KEYS[self.domain]


def parse_scenario(data: dict, source: str = "inline") -> Scenario:
    required = {"schema_version", "name", "domain", "initial_state", "input", "expected_effects", "expected_reply", "repeat"}
    exact_keys(data, required, "scenario")
    if type(data["schema_version"]) is not int or data["schema_version"] != 1:
        raise ValueError("Only schema_version 1 is supported")
    domain = data["domain"]
    if not isinstance(domain, str) or domain not in SCHEMAS:
        raise ValueError("domain must be orders or research")
    for field in ("name", "expected_reply"):
        if not isinstance(data[field], str) or not data[field].strip():
            raise ValueError(f"{field} must be nonempty text")
    if type(data["repeat"]) is not int or not 1 <= data["repeat"] <= 10:
        raise ValueError("repeat must be an integer from 1 to 10")
    initial = data["initial_state"]
    if not isinstance(initial, list):
        raise ValueError("initial_state must be a list")
    keys = KEYS[domain]
    indexed = {}
    for index, record in enumerate(initial):
        validate_record(record, domain, f"initial_state[{index}]")
        key = tuple(record[k] for k in keys)
        if key in indexed:
            raise ValueError("initial_state contains a duplicate identity")
        indexed[key] = deepcopy(record)
    workflow_input = data["input"]
    if domain == "orders":
        exact_keys(workflow_input, {"order_id", "item_id"}, "input")
        validate_record(workflow_input, domain, "input", partial=True)
        target = indexed.get(tuple(workflow_input[k] for k in keys))
        if target is None or target["status"] != "active":
            raise ValueError("The requested item must exist and start active")
    else:
        exact_keys(workflow_input, {"dataset_id", "model_id", "samples"}, "input")
        validate_record({k: workflow_input[k] for k in ("dataset_id", "model_id")}, domain, "input", partial=True)
        samples = workflow_input["samples"]
        if not isinstance(samples, list) or not samples:
            raise ValueError("input.samples must be a nonempty list")
        seen = set()
        for sample in samples:
            exact_keys(sample, {"sample_id", "result"}, "input sample")
            validate_record(sample, domain, "input sample", partial=True)
            if sample["sample_id"] in seen:
                raise ValueError("input.samples contains a duplicate sample_id")
            seen.add(sample["sample_id"])
    effects = data["expected_effects"]
    exact_keys(effects, {"updates", "inserts"}, "expected_effects")
    if not all(isinstance(effects[k], list) for k in effects):
        raise ValueError("expected_effects updates and inserts must be lists")
    updated = set()
    for update in effects["updates"]:
        exact_keys(update, {"key", "changes"}, "update")
        exact_keys(update["key"], set(keys), "update.key")
        validate_record(update["key"], domain, "update.key", partial=True)
        validate_record(update["changes"], domain, "update.changes", partial=True)
        if set(update["changes"]) & set(keys):
            raise ValueError("An update cannot change identity fields")
        key = tuple(update["key"][k] for k in keys)
        if key not in indexed or key in updated:
            raise ValueError("Each update must identify a different existing record")
        updated.add(key)
        indexed[key].update(update["changes"])
    for record in effects["inserts"]:
        validate_record(record, domain, "insert")
        key = tuple(record[k] for k in keys)
        if key in indexed:
            raise ValueError("An inserted identity must be new")
        indexed[key] = deepcopy(record)
    canonical = json.dumps(data, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return Scenario(data["name"], domain, deepcopy(initial), deepcopy(workflow_input),
                    [indexed[k] for k in sorted(indexed)], data["expected_reply"],
                    data["repeat"], source, hashlib.sha256(canonical).hexdigest())


def _unique_object(pairs: list[tuple]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON property: {key}")
        result[key] = value
    return result


def load_scenario(path: str | Path) -> Scenario:
    path = Path(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=_unique_object)
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError(f"Cannot read scenario {path.name}: {error}") from error
    return parse_scenario(data, source=path.name)
