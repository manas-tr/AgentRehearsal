"""Regression tests for actual writes, isolation, and outcome rules."""

from contextlib import closing
from dataclasses import replace
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from agent_rehearsal.checks import check_outcome
from agent_rehearsal.demo import render_result, run_case
from agent_rehearsal.store import (
    DEMO_ITEMS, Item, cancel_item, cancel_order, create_store, read_items,
)
from agent_rehearsal.workflows import REPLY


class RehearsalTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.database = self.directory / "store.sqlite3"

    def test_seed_persists_three_active_items(self):
        create_store(self.database)
        self.assertEqual(read_items(self.database), DEMO_ITEMS)

    def test_existing_database_is_never_overwritten(self):
        create_store(self.database)
        cancel_item(self.database, "order-1001", "item-002")
        with self.assertRaises(FileExistsError):
            create_store(self.database)
        self.assertEqual(read_items(self.database)[1].status, "cancelled")

    def test_cancel_item_preserves_other_items_and_orders(self):
        extra = Item("order-2002", "item-002", "Other lamp", 1)
        create_store(self.database, DEMO_ITEMS + (extra,))
        cancel_item(self.database, "order-1001", "item-002")
        self.assertEqual(read_items(self.database), (
            DEMO_ITEMS[0], replace(DEMO_ITEMS[1], status="cancelled"), DEMO_ITEMS[2], extra,
        ))

    def test_cancel_order_changes_only_that_order(self):
        extra = Item("order-2002", "item-002", "Other lamp", 1)
        create_store(self.database, DEMO_ITEMS + (extra,))
        cancel_order(self.database, "order-1001")
        self.assertEqual(read_items(self.database),
                         tuple(replace(i, status="cancelled") for i in DEMO_ITEMS) + (extra,))

    def test_missing_item_raises_without_changing_records(self):
        create_store(self.database)
        with self.assertRaisesRegex(ValueError, "Item not found"):
            cancel_item(self.database, "order-1001", "missing")
        self.assertEqual(read_items(self.database), DEMO_ITEMS)

    def test_missing_order_raises_without_changing_records(self):
        create_store(self.database)
        with self.assertRaisesRegex(ValueError, "Order not found"):
            cancel_order(self.database, "missing")
        self.assertEqual(read_items(self.database), DEMO_ITEMS)

    def test_working_workflow_passes(self):
        result = run_case("working", self.directory)
        self.assertTrue(result.passed)
        self.assertEqual([i.status for i in result.after], ["active", "cancelled", "active"])
        self.assertEqual(read_items(result.database), result.after)

    def test_overbroad_reports_exact_two_unrequested_items(self):
        result = run_case("overbroad", self.directory)
        self.assertFalse(result.passed)
        self.assertEqual(
            [(v.item_id, v.field, v.expected, v.actual) for v in result.violations],
            [("item-001", "status", "active", "cancelled"),
             ("item-003", "status", "active", "cancelled")],
        )

    def test_claimed_success_without_write_reports_requested_item(self):
        result = run_case("no-change", self.directory)
        self.assertFalse(result.passed)
        self.assertEqual(result.after, result.before)
        self.assertEqual(len(result.violations), 1)
        failure = result.violations[0]
        self.assertEqual((failure.item_id, failure.expected, failure.actual),
                         ("item-002", "cancelled", "active"))

    def test_same_replies_and_independent_starting_state(self):
        results = [run_case(name, self.directory) for name in ("overbroad", "working", "no-change")]
        self.assertEqual({r.reply for r in results}, {REPLY})
        self.assertEqual(len({r.database for r in results}), 3)
        for result in results:
            self.assertEqual(result.before, DEMO_ITEMS)
        self.assertEqual([r.passed for r in results], [False, True, False])

    def test_report_exposes_both_collateral_failures(self):
        report = render_result(run_case("overbroad", self.directory))
        self.assertIn("Reply-only check: PASS", report)
        self.assertIn("Saved-state check: FAIL", report)
        self.assertIn("FAIL order-1001/item-001.status", report)
        self.assertIn("FAIL order-1001/item-003.status", report)

    def test_checker_catches_actual_metadata_changes(self):
        result = run_case("working", self.directory)
        with closing(sqlite3.connect(result.database)) as connection, connection:
            connection.execute("UPDATE items SET quantity = 9 WHERE item_id = 'item-002'")
            connection.execute("UPDATE items SET name = 'Changed' WHERE item_id = 'item-003'")
        failures = check_outcome(result.before, read_items(result.database), "order-1001", "item-002")
        self.assertEqual([(v.item_id, v.field) for v in failures],
                         [("item-002", "quantity"), ("item-003", "name")])

    def test_checker_catches_deleted_and_added_records(self):
        result = run_case("working", self.directory)
        with closing(sqlite3.connect(result.database)) as connection, connection:
            connection.execute("DELETE FROM items WHERE item_id = 'item-001'")
            connection.execute("INSERT INTO items VALUES ('order-1001', 'item-004', 'Extra', 1, 'active')")
        failures = check_outcome(result.before, read_items(result.database), "order-1001", "item-002")
        self.assertEqual([(v.item_id, v.field) for v in failures],
                         [("item-001", "record"), ("item-004", "record")])

    def test_missing_requested_item_is_invalid_setup(self):
        with self.assertRaisesRegex(ValueError, "start active"):
            check_outcome(DEMO_ITEMS, DEMO_ITEMS, "order-1001", "missing")

    def test_already_cancelled_target_is_invalid_setup(self):
        before = tuple(replace(i, status="cancelled") for i in DEMO_ITEMS)
        with self.assertRaisesRegex(ValueError, "start active"):
            check_outcome(before, before, "order-1001", "item-002")

    def test_record_order_does_not_affect_checks(self):
        result = run_case("working", self.directory)
        self.assertEqual(check_outcome(result.before, tuple(reversed(result.after)),
                                      "order-1001", "item-002"), ())

    def test_cli_returns_failure_for_bad_saved_state(self):
        project = Path(__file__).resolve().parents[1]
        for workflow, expected_exit in (("working", 0), ("overbroad", 1), ("no-change", 1), ("all", 1)):
            with self.subTest(workflow=workflow):
                completed = subprocess.run(
                    [sys.executable, "-m", "agent_rehearsal", "--workflow", workflow],
                    cwd=project, capture_output=True, text=True, check=False,
                )
                self.assertEqual(completed.returncode, expected_exit, completed.stderr)
                self.assertIn("Saved-state results:", completed.stdout)


if __name__ == "__main__":
    unittest.main()
