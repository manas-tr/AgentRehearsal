from contextlib import closing, redirect_stderr
from copy import deepcopy
import io
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

from agent_rehearsal.__main__ import bundled_scenario, main
from agent_rehearsal.assertions import compare_records
from agent_rehearsal.report import html_report, write_reports
from agent_rehearsal.runner import run_scenario
from agent_rehearsal.scenario import load_scenario, parse_scenario
from agent_rehearsal.store import cancel_item

FIXTURES = Path(__file__).resolve().parents[1] / "agent_rehearsal/scenarios"


class RunnerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.order = bundled_scenario("orders")
        self.research = bundled_scenario("research")
        self.data = json.loads((FIXTURES / "cancel-item.json").read_text())

    def test_new_runner_catches_both_order_regressions(self):
        results = [run_scenario(self.order, name, self.directory) for name in ("working", "overbroad", "no-change")]
        self.assertEqual([r.passed for r in results], [True, False, False])
        self.assertEqual([len(r.failures) for r in results], [0, 2, 1])
        self.assertTrue(all(r.reply_passed for r in results))
        self.assertEqual([f.key["item_id"] for f in results[1].failures], ["item-001", "item-003"])

    def test_resume_twice_saves_each_sample_once(self):
        result = run_scenario(self.research, "resume", self.directory)
        result.assert_passed()
        self.assertEqual(len(result.replies), 2)
        self.assertEqual(len(result.after), 3)
        self.assertEqual(result.after[0], result.before[0])
        self.assertEqual({r["model_id"] for r in result.after}, {"baseline-v1"})

    def test_duplicate_results_are_not_collapsed(self):
        result = run_scenario(self.research, "duplicate", self.directory)
        self.assertFalse(result.passed)
        self.assertEqual([f.actual for f in result.failures], [3, 2, 2])
        self.assertEqual([f.expected for f in result.failures], [1, 1, 1])
        self.assertTrue(all(f.rule == "record_count" for f in result.failures))

    def test_wrong_model_reports_missing_and_unexpected_records(self):
        result = run_scenario(self.research, "wrong-provenance", self.directory)
        self.assertFalse(result.passed)
        self.assertEqual(len(result.failures), 4)
        self.assertEqual(sum(f.actual == 0 for f in result.failures), 2)
        self.assertTrue(any(f.key["model_id"] == "baseline-v1-wrong" for f in result.failures))

    def test_custom_workflow_uses_same_checker(self):
        def custom(database, inputs):
            cancel_item(database, **inputs)
            return "I cancelled that item."
        result = run_scenario(self.order, custom, self.directory)
        result.assert_passed()
        self.assertEqual(result.workflow, "custom")

    def test_assertion_failure_names_exact_record(self):
        result = run_scenario(self.order, "no-change", self.directory)
        with self.assertRaisesRegex(AssertionError, "item-002"):
            result.assert_passed()

    def test_workflow_exception_after_commit_is_reported(self):
        def failing(database, inputs):
            cancel_item(database, **inputs)
            raise RuntimeError("interrupted after write")
        result = run_scenario(self.order, failing, self.directory)
        self.assertFalse(result.passed)
        self.assertEqual(result.after[1]["status"], "cancelled")
        self.assertIn("interrupted after write", result.error)
        self.assertEqual(result.failures, [])

    def test_deleted_table_fails_closed(self):
        def broken(database, inputs):
            with closing(sqlite3.connect(database)) as connection, connection:
                connection.execute("DROP TABLE items")
            return "done"
        result = run_scenario(self.order, broken, self.directory)
        self.assertFalse(result.passed)
        self.assertIn("Cannot read saved state", result.error)

    def test_runs_never_reuse_databases(self):
        first = run_scenario(self.order, "overbroad", self.directory)
        second = run_scenario(self.order, "working", self.directory)
        self.assertNotEqual(first.database, second.database)
        self.assertEqual(first.before, second.before)
        second.assert_passed()

    def test_workflow_cannot_mutate_scenario_input(self):
        original = deepcopy(self.order.workflow_input)
        def mutating(database, inputs):
            inputs.clear()
            return "done"
        run_scenario(self.order, mutating, self.directory)
        self.assertEqual(self.order.workflow_input, original)

    def test_new_case_does_not_require_demo_edits(self):
        self.data["name"] = "Cancel the cable instead"
        self.data["input"]["item_id"] = "item-003"
        self.data["expected_effects"]["updates"][0]["key"]["item_id"] = "item-003"
        scenario = parse_scenario(self.data)
        result = run_scenario(scenario, "working", self.directory)
        result.assert_passed()
        self.assertEqual([r["status"] for r in result.after], ["active", "active", "cancelled"])

    def test_fixture_rejects_unknown_fields(self):
        self.data["unexpected"] = "typo"
        with self.assertRaisesRegex(ValueError, "exactly"):
            parse_scenario(self.data)

    def test_fixture_rejects_unknown_version(self):
        self.data["schema_version"] = 2
        with self.assertRaisesRegex(ValueError, "schema_version"):
            parse_scenario(self.data)

    def test_fixture_rejects_duplicate_initial_identity(self):
        self.data["initial_state"].append(self.data["initial_state"][0])
        with self.assertRaisesRegex(ValueError, "duplicate identity"):
            parse_scenario(self.data)

    def test_fixture_rejects_boolean_quantity(self):
        self.data["initial_state"][0]["quantity"] = True
        with self.assertRaisesRegex(ValueError, "invalid type"):
            parse_scenario(self.data)

    def test_fixture_rejects_updates_to_unknown_records(self):
        self.data["expected_effects"]["updates"][0]["key"]["item_id"] = "missing"
        with self.assertRaisesRegex(ValueError, "existing record"):
            parse_scenario(self.data)

    def test_fixture_rejects_identity_changes(self):
        self.data["expected_effects"]["updates"][0]["changes"] = {"item_id": "other"}
        with self.assertRaisesRegex(ValueError, "identity"):
            parse_scenario(self.data)

    def test_fixture_rejects_duplicate_json_properties(self):
        path = self.directory / "duplicate.json"
        path.write_text('{"name": "first", "name": "second"}')
        with self.assertRaisesRegex(ValueError, "Duplicate JSON"):
            load_scenario(path)

    def test_fixture_hash_tracks_semantic_changes(self):
        original = parse_scenario(self.data)
        reordered = parse_scenario(dict(reversed(list(self.data.items()))))
        self.assertEqual(original.sha256, reordered.sha256)
        self.data["name"] = "Different case"
        self.assertNotEqual(original.sha256, parse_scenario(self.data).sha256)

    def test_html_escapes_fixture_and_workflow_text(self):
        self.data["name"] = '<script>alert("fixture")</script>'
        self.data["initial_state"][0]["name"] = '<img src=x onerror=alert(1)>'
        scenario = parse_scenario(self.data)
        result = run_scenario(scenario, "working", self.directory)
        page = html_report([result])
        self.assertNotIn("<script>", page)
        self.assertNotIn("<img src=x", page)
        self.assertIn("&lt;script&gt;", page)
        self.assertIn("default-src 'none'", page)

    def test_reports_match_run_results_and_do_not_overwrite(self):
        result = run_scenario(self.order, "overbroad", self.directory)
        write_reports([result], self.directory)
        payload = json.loads((self.directory / "report.json").read_text())
        self.assertFalse(payload["passed"])
        self.assertEqual(len(payload["results"][0]["failures"]), 2)
        self.assertEqual(payload["results"][0]["after"], result.after)
        self.assertTrue((self.directory / payload["results"][0]["database"]).is_file())
        with self.assertRaises(FileExistsError):
            write_reports([result], self.directory)

    def test_cli_invalid_scenario_returns_two_without_creating_runs(self):
        output = self.directory / "output"
        with redirect_stderr(io.StringIO()):
            code = main(["run", str(self.directory / "missing.json"), "--output", str(output)])
        self.assertEqual(code, 2)
        self.assertFalse(output.exists())

    def test_cli_unknown_workflow_returns_two(self):
        with redirect_stderr(io.StringIO()):
            code = main(["demo", "--workflow", "typo", "--output", str(self.directory / "out")])
        self.assertEqual(code, 2)

    def test_reply_only_result_does_not_override_saved_state(self):
        def custom(database, inputs):
            cancel_item(database, **inputs)
            return "Different wording"
        result = run_scenario(self.order, custom, self.directory)
        self.assertTrue(result.passed)
        self.assertFalse(result.reply_passed)

    def test_comparison_catches_removed_records_and_metadata_changes(self):
        after = deepcopy(self.order.expected_state)
        after.pop(0)
        after[0]["quantity"] = 42
        failures = compare_records(self.order.expected_state, after, self.order.keys)
        self.assertEqual([(f.key["item_id"], f.field) for f in failures],
                         [("item-001", "record_count"), ("item-002", "quantity")])


if __name__ == "__main__":
    unittest.main()
