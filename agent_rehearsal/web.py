"""Request validation and temporary runs for the public web interface."""

import base64
from importlib.resources import files
import io
import json
from pathlib import Path
import tempfile
import zipfile

from .domains import workflow_names
from .report import write_reports
from .runner import run_scenario
from .scenario import _unique_object, exact_keys, parse_scenario

MAX_BODY_BYTES = 32768
MAX_RECORDS = 30
MAX_TEXT_LENGTH = 256
MAX_REPEAT = 3


def _reject_constant(value: str):
    raise ValueError(f"Invalid JSON value: {value}")


def catalog() -> dict:
    scenarios = []
    for domain, filename in (("orders", "cancel-item.json"), ("research", "resume-evaluation.json")):
        data = json.loads(files("agent_rehearsal").joinpath("scenarios", filename).read_text(encoding="utf-8"))
        scenarios.append({"id": domain, "scenario": data, "workflows": workflow_names(domain)})
    return {"scenarios": scenarios, "limits": {"bytes": MAX_BODY_BYTES, "records": MAX_RECORDS, "repeat": MAX_REPEAT}}


def _bounded(value: object, depth: int = 0) -> None:
    if depth > 12:
        raise ValueError("JSON nesting is too deep")
    if isinstance(value, str) and len(value) > MAX_TEXT_LENGTH:
        raise ValueError(f"Text fields must be at most {MAX_TEXT_LENGTH} characters")
    if isinstance(value, list):
        if len(value) > MAX_RECORDS:
            raise ValueError(f"Lists must contain at most {MAX_RECORDS} records")
        for item in value:
            _bounded(item, depth + 1)
    elif isinstance(value, dict):
        for key, item in value.items():
            _bounded(key, depth + 1)
            _bounded(item, depth + 1)
    elif type(value) is int and not -(2**31) <= value < 2**31:
        raise ValueError("Integer values must fit in a signed 32-bit field")


def execute_request(body: bytes) -> dict:
    if len(body) > MAX_BODY_BYTES:
        raise ValueError("Request exceeds 32 KB")
    try:
        data = json.loads(body.decode("utf-8"), object_pairs_hook=_unique_object,
                          parse_constant=_reject_constant)
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError) as error:
        raise ValueError("Enter valid UTF-8 JSON") from error
    exact_keys(data, {"scenario", "workflows"}, "request")
    _bounded(data)
    scenario = parse_scenario(data["scenario"], source="web-case.json")
    if scenario.repeat > MAX_REPEAT:
        raise ValueError(f"The public runner allows at most {MAX_REPEAT} executions per workflow")
    selected = data["workflows"]
    allowed = workflow_names(scenario.domain)
    if not isinstance(selected, list) or not selected or any(type(name) is not str or name not in allowed for name in selected):
        raise ValueError(f"Choose a supported workflow: {', '.join(allowed)}")
    if len(selected) != len(set(selected)):
        raise ValueError("Select each workflow only once")
    # Every request owns these files. Nothing is kept on the server after returning.
    with tempfile.TemporaryDirectory(prefix="agent-rehearsal-web-") as temporary:
        directory = Path(temporary)
        results = [run_scenario(scenario, name, directory) for name in selected]
        write_reports(results, directory)
        report = json.loads((directory / "report.json").read_text(encoding="utf-8"))
        text = (directory / "report.txt").read_text(encoding="utf-8")
        for result in results:
            text = text.replace(str(result.database.resolve()), result.to_dict()["database"])
        (directory / "report.txt").write_text(text, encoding="utf-8")
        (directory / "scenario.json").write_text(json.dumps(data["scenario"], indent=2), encoding="utf-8")
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            for file in sorted(directory.rglob("*")):
                if file.is_file():
                    archive.write(file, file.relative_to(directory).as_posix())
        return {"report": report, "archive_base64": base64.b64encode(buffer.getvalue()).decode("ascii")}
