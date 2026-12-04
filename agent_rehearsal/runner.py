"""One runner and one assertion engine for both stores."""

from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
import tempfile
from typing import Callable

from .assertions import Failure, compare_records
from .domains import get_workflow, seed, snapshot
from .scenario import Scenario

Workflow = Callable[[Path, dict], str]


@dataclass
class RunResult:
    scenario: Scenario
    workflow: str
    database: Path
    started_at: str
    before: list[dict]
    after: list[dict]
    replies: list[str]
    failures: list[Failure]
    error: str | None = None

    @property
    def passed(self) -> bool:
        return not self.failures and self.error is None

    @property
    def reply_passed(self) -> bool:
        return len(self.replies) == self.scenario.repeat and all(r == self.scenario.reply for r in self.replies)

    def assert_passed(self) -> None:
        if not self.passed:
            details = [f"{f.key}.{f.field}: expected {f.expected!r}, saved {f.actual!r}" for f in self.failures]
            raise AssertionError(f"{self.workflow} failed: " + (self.error or "; ".join(details)))

    def to_dict(self) -> dict:
        return {"scenario": self.scenario.name, "domain": self.scenario.domain,
                "fixture": self.scenario.source, "fixture_sha256": self.scenario.sha256,
                "workflow": self.workflow, "started_at": self.started_at,
                "database": f"{self.database.parent.name}/{self.database.name}",
                "input": self.scenario.workflow_input, "repeat": self.scenario.repeat,
                "expected_reply": self.scenario.reply, "replies": self.replies,
                "reply_passed": self.reply_passed, "passed": self.passed,
                "before": self.before, "expected": self.scenario.expected_state, "after": self.after,
                "failures": [failure.to_dict() for failure in self.failures], "error": self.error}


def run_scenario(scenario: Scenario, workflow: str | Workflow, output_dir: Path) -> RunResult:
    action = get_workflow(scenario.domain, workflow) if isinstance(workflow, str) else workflow
    name = workflow if isinstance(workflow, str) else getattr(workflow, "__name__", "custom")
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="case-", dir=output_dir))
    database = directory / "state.sqlite3"
    started = datetime.now(timezone.utc).isoformat()
    seed(database, scenario.domain, scenario.initial_state)
    before = snapshot(database, scenario.domain)
    replies, error = [], None
    try:
        for _ in range(scenario.repeat):
            reply = action(database, deepcopy(scenario.workflow_input))
            if not isinstance(reply, str):
                raise TypeError("A workflow must return a string reply")
            replies.append(reply)
    except Exception as exception:
        error = f"{type(exception).__name__}: {exception}"
    try:
        after = snapshot(database, scenario.domain)
    except Exception as exception:
        after = []
        error = (error + "; " if error else "") + f"Cannot read saved state: {type(exception).__name__}: {exception}"
    failures = compare_records(scenario.expected_state, after, scenario.keys)
    return RunResult(scenario, name, database, started, before, after, replies, failures, error)
