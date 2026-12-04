"""Store adapters and local scripted workflows for the two example domains."""

from contextlib import closing
from dataclasses import asdict
from pathlib import Path
import sqlite3

from .store import Item, create_store, read_items
from .workflows import WORKFLOWS


def seed(path: Path, domain: str, records: list[dict]) -> None:
    if domain == "orders":
        create_store(path, tuple(Item(**record) for record in records))
        return
    with path.open("xb"):
        pass
    with closing(sqlite3.connect(path)) as connection, connection:
        # Row IDs let the store represent the duplicate-write bug we want to detect.
        connection.execute("CREATE TABLE results (row_id INTEGER PRIMARY KEY, "
                           "dataset_id TEXT NOT NULL, model_id TEXT NOT NULL, "
                           "sample_id TEXT NOT NULL, result TEXT NOT NULL)")
        connection.executemany("INSERT INTO results(dataset_id, model_id, sample_id, result) VALUES (?, ?, ?, ?)",
                               [(r["dataset_id"], r["model_id"], r["sample_id"], r["result"]) for r in records])


def snapshot(path: Path, domain: str) -> list[dict]:
    if domain == "orders":
        return [asdict(item) for item in read_items(path)]
    with closing(sqlite3.connect(path)) as connection:
        connection.row_factory = sqlite3.Row
        return [dict(row) for row in connection.execute(
            "SELECT dataset_id, model_id, sample_id, result FROM results "
            "ORDER BY dataset_id, model_id, sample_id, row_id")]


def resume_evaluation(path: Path, workflow_input: dict, mode: str = "resume") -> str:
    dataset, model = workflow_input["dataset_id"], workflow_input["model_id"]
    with closing(sqlite3.connect(path)) as connection, connection:
        for sample in workflow_input["samples"]:
            existing = connection.execute(
                "SELECT 1 FROM results WHERE dataset_id = ? AND model_id = ? AND sample_id = ?",
                (dataset, model, sample["sample_id"]),
            ).fetchone()
            if mode != "duplicate" and existing:
                continue
            saved_model = model + "-wrong" if mode == "wrong-provenance" else model
            connection.execute(
                "INSERT INTO results(dataset_id, model_id, sample_id, result) VALUES (?, ?, ?, ?)",
                (dataset, saved_model, sample["sample_id"], sample["result"]),
            )
    return "Evaluation resumed."


def workflow_names(domain: str) -> tuple[str, ...]:
    return tuple(WORKFLOWS) if domain == "orders" else ("resume", "duplicate", "wrong-provenance")


def get_workflow(domain: str, name: str):
    if name not in workflow_names(domain):
        raise ValueError(f"Unknown {domain} workflow {name!r}; choose from {', '.join(workflow_names(domain))}")
    if domain == "orders":
        return lambda path, inputs: WORKFLOWS[name](path, inputs["order_id"], inputs["item_id"])
    return lambda path, inputs: resume_evaluation(path, inputs, name)
