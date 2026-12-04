"""Terminal, JSON and standalone HTML views of the same observed results."""

from collections import defaultdict
from html import escape
from importlib.resources import files
import json
from pathlib import Path

from .runner import RunResult


def text_report(results: list[RunResult]) -> str:
    lines = []
    for result in results:
        lines.extend([f"\n=== {result.workflow} ===", f"Scenario: {result.scenario.name}",
                      f"Input: {json.dumps(result.scenario.workflow_input, ensure_ascii=False)}",
                      f"Executions: {result.scenario.repeat}"])
        for reply in result.replies:
            lines.append(f"Reply: {reply}")
        lines.append(f"Reply-only check: {'PASS' if result.reply_passed else 'FAIL'}")
        lines.append(f"Database: {result.database.resolve()}")
        for record in result.after:
            lines.append("  SAVED " + json.dumps(record, ensure_ascii=False))
        lines.append(f"Saved-state check: {'PASS' if result.passed else 'FAIL'}")
        for failure in result.failures:
            identity = "/".join(failure.key.values())
            lines.append(f"  FAIL {identity}.{failure.field}: expected {failure.expected!r}, saved {failure.actual!r}")
        if result.error:
            lines.append(f"  ERROR {result.error}")
    passed = sum(result.passed for result in results)
    lines.append(f"\nSaved-state results: {passed} passed, {len(results) - passed} failed.")
    lines.append("Scripted actions; live model tool selection is not evaluated.")
    return "\n".join(lines)


CSS = files("agent_rehearsal").joinpath("report.css").read_text(encoding="utf-8")


def _value(value: object) -> str:
    return escape(str(value))


def _card(result: RunResult, index: int) -> str:
    scenario = result.scenario
    expected = {tuple(row[k] for k in scenario.keys): row for row in scenario.expected_state}
    saved = defaultdict(list)
    for record in result.after:
        saved[tuple(record[k] for k in scenario.keys)].append(record)
    rows = []
    field = "status" if scenario.domain == "orders" else "result"
    for key in sorted(expected.keys() | saved.keys()):
        wanted, actual = expected.get(key), saved[key]
        expected_value = wanted[field] if wanted else "absent"
        actual_value = ", ".join(record[field] for record in actual) if actual else "missing"
        matches = len(actual) == 1 and wanted == actual[0]
        identity = key[-1]
        label = (wanted or (actual[0] if actual else {})).get("name", " / ".join(key[:-1]))
        rows.append(f'<tr class="{"" if matches else "bad"}"><td><span class="identity">{_value(identity)}</span>'
                    f'<span class="record-label">{_value(label)}</span></td><td>{_value(expected_value)}</td>'
                    f'<td>{_value(actual_value)}' + (f'<span class="record-label">{len(actual)} records</span>' if len(actual) > 1 else '') + '</td></tr>')
    failures = []
    for failure in result.failures:
        identity = "/".join(failure.key.values())
        failures.append(f'<li><strong>{_value(identity)}.{_value(failure.field)}</strong><br>'
                        f'Expected {_value(failure.expected)}; saved {_value(failure.actual)}.</li>')
    if result.error:
        failures.append(f'<li><strong>Execution error</strong><br>{_value(result.error)}</li>')
    state = "pass" if result.passed else "fail"
    evidence = json.dumps({"before": result.before, "expected": scenario.expected_state, "saved": result.after}, indent=2, ensure_ascii=False)
    return f'''<article id="case-{index}"><div class="card-head"><span class="subtle">WORKFLOW</span>
<h2>{_value(result.workflow)}</h2><span class="badge {state}">SAVED STATE: {state.upper()}</span>
<p class="reply">&ldquo;{_value(result.replies[-1] if result.replies else 'No reply')}&rdquo;</p>
<p class="subtle">Reply check: {'PASS' if result.reply_passed else 'FAIL'} <span aria-hidden="true">/</span> {scenario.repeat} execution{'s' if scenario.repeat != 1 else ''}</p></div>
<div class="content"><div class="table-wrap"><table><thead><tr><th>Record</th><th>Expected</th><th>Saved</th></tr></thead><tbody>{''.join(rows)}</tbody></table></div>
{'<ul class="findings">' + ''.join(failures) + '</ul>' if failures else '<p class="ok">Saved records match the expected result.</p>'}
<details><summary>Before, expected and saved records</summary><pre>{escape(evidence)}</pre></details>
<details><summary>Run details</summary><p class="subtle">Fixture: {_value(scenario.source)}<br>SHA-256: {_value(scenario.sha256)}<br>Started: {_value(result.started_at)}</p>
<a href="{escape(result.database.parent.name, quote=True)}/state.sqlite3">SQLite database</a></details></div></article>'''


def html_report(results: list[RunResult]) -> str:
    passed = sum(result.passed for result in results)
    scenario = results[0].scenario
    if scenario.domain == "orders":
        description = f'Request: cancel {scenario.workflow_input["item_id"]} in {scenario.workflow_input["order_id"]}. Apply the declared effects; preserve unspecified fields.'
    else:
        description = f'Resume the evaluation {scenario.repeat} times. Save each sample once and preserve the dataset, model and existing results.'
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>{_value(scenario.name)} | Agent Rehearsal</title><style>{CSS}</style></head><body>
<a class="skip-link" href="#results">Skip to results</a>
<nav class="topbar" aria-label="Report navigation"><a class="brand" href="#top"><span class="brand-mark" aria-hidden="true">ar/</span>Agent Rehearsal</a>
<div class="nav-links"><span class="local-label">RUN REPORT</span><a href="report.json" download>JSON</a><a href="report.txt" download>Text</a></div></nav>
<header id="top"><div class="eyebrow"><span class="accent-square" aria-hidden="true"></span> REHEARSAL REPORT <span>/</span> {_value(scenario.domain)}</div><h1>{_value(scenario.name)}.</h1>
<p>Expected and saved records for each workflow.</p></header>
<main><section class="summary" aria-label="Run summary"><div class="metric"><strong>{len(results)}</strong><span>workflows</span></div>
<div class="metric"><strong>{passed}</strong><span>passed</span></div><div class="metric"><strong>{len(results)-passed}</strong><span>failed</span></div>
<div class="metric"><strong>{sum(r.reply_passed for r in results)}/{len(results)}</strong><span>replies match</span></div></section>
<div class="notice"><strong>EXPECTED OUTCOME</strong><span>{_value(description)}</span></div>
<div class="section-label"><span>SAVED STATE</span><span>INDEPENDENT SQLITE STORES</span></div>
<section id="results" class="grid" aria-label="Workflow results">{''.join(_card(result, index) for index, result in enumerate(results))}</section>
<footer><span>Agent Rehearsal <span aria-hidden="true">/</span> 0.1.1</span><p>Checks read committed records after execution. Scripted actions; live model tool selection is not evaluated.<br>
Standalone report. No server, external assets or network requests.</p><a href="report.json" download>Download JSON</a></footer></main></body></html>'''


def write_reports(results: list[RunResult], directory: Path) -> None:
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    payload = {"report_version": 1, "passed": all(r.passed for r in results), "results": [r.to_dict() for r in results]}
    for filename, content in (("report.json", json.dumps(payload, indent=2, ensure_ascii=False) + "\n"),
                              ("report.html", html_report(results)), ("report.txt", text_report(results) + "\n")):
        with (directory / filename).open("x", encoding="utf-8") as handle:
            handle.write(content)
