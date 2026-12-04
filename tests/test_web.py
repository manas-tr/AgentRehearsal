import base64
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zipfile

from api.run import handler
from agent_rehearsal.web import catalog, execute_request


class WebTests(unittest.TestCase):
    def setUp(self):
        self.case = catalog()["scenarios"][0]["scenario"]

    def run_case(self, case=None, workflows=None):
        return execute_request(json.dumps({"scenario": case or self.case, "workflows": workflows or ["working", "overbroad", "no-change"]}).encode())

    def test_web_runs_real_workflows(self):
        results = self.run_case()["report"]["results"]
        self.assertEqual([r["passed"] for r in results], [True, False, False])
        self.assertEqual([row["status"] for row in results[1]["after"]], ["cancelled"] * 3)

    def test_download_contains_reports_input_and_databases(self):
        response = self.run_case()
        with zipfile.ZipFile(io.BytesIO(base64.b64decode(response["archive_base64"]))) as bundle:
            self.assertTrue({"report.html", "report.json", "report.txt", "scenario.json"} <= set(bundle.namelist()))
            self.assertEqual(json.loads(bundle.read("scenario.json")), self.case)
            for result in response["report"]["results"]:
                self.assertTrue(bundle.read(result["database"]).startswith(b"SQLite format 3"))
            self.assertNotIn("agent-rehearsal-web-", bundle.read("report.txt").decode())

    def test_databases_are_removed_after_response(self):
        original = tempfile.TemporaryDirectory
        paths = []
        def capture(*args, **kwargs):
            directory = original(*args, **kwargs)
            paths.append(Path(directory.name))
            return directory
        with patch("agent_rehearsal.web.tempfile.TemporaryDirectory", side_effect=capture):
            self.run_case(workflows=["working"])
        self.assertTrue(paths)
        self.assertTrue(all(not path.exists() for path in paths))

    def test_research_uses_same_web_runner(self):
        case = catalog()["scenarios"][1]["scenario"]
        results = self.run_case(case, ["resume", "duplicate", "wrong-provenance"])["report"]["results"]
        self.assertEqual([result["passed"] for result in results], [True, False, False])

    def test_parallel_requests_keep_separate_data(self):
        other = deepcopy(self.case)
        other["name"] = "Second user"
        other["initial_state"][0]["name"] = "Second notebook"
        with ThreadPoolExecutor(max_workers=2) as pool:
            one = pool.submit(self.run_case, self.case, ["working"])
            two = pool.submit(self.run_case, other, ["working"])
            first, second = one.result()["report"]["results"][0], two.result()["report"]["results"][0]
        self.assertEqual(first["after"][0]["name"], "Notebook")
        self.assertEqual(second["after"][0]["name"], "Second notebook")
        self.assertNotEqual(first["database"], second["database"])

    def test_unknown_workflow_cannot_execute_code(self):
        with self.assertRaisesRegex(ValueError, "supported workflow"):
            self.run_case(workflows=["__import__('os').system('anything')"])

    def test_invalid_json_is_rejected(self):
        for body in (b"not json", b"\xff", b'{"scenario":NaN}', b"[" * 1000):
            with self.subTest(body=body[:15]), self.assertRaises(ValueError):
                execute_request(body)

    def test_request_size_is_bounded(self):
        with self.assertRaisesRegex(ValueError, "32 KB"):
            execute_request(b"x" * 32769)

    def test_record_count_is_bounded(self):
        self.case["initial_state"] *= 11
        with self.assertRaisesRegex(ValueError, "30 records"):
            self.run_case()

    def test_repeat_is_bounded(self):
        self.case["repeat"] = 4
        with self.assertRaisesRegex(ValueError, "3 executions"):
            self.run_case()

    def test_duplicate_workflow_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "only once"):
            self.run_case(workflows=["working", "working"])

    def test_long_fields_are_rejected(self):
        self.case["name"] = "x" * 257
        with self.assertRaisesRegex(ValueError, "256 characters"):
            self.run_case()

    def http(self, method="GET", headers=None, body=b""):
        class Socket:
            def __init__(self, request):
                self.request = io.BytesIO(request)
                self.output = bytearray()
            def makefile(self, *args):
                return self.request
            def sendall(self, data):
                self.output.extend(data)
        fields = {"Host": "localhost", **(headers or {})}
        request = f"{method} /api/run HTTP/1.1\r\n" + "".join(f"{key}: {value}\r\n" for key, value in fields.items()) + "\r\n"
        socket = Socket(request.encode() + body)
        handler(socket, ("127.0.0.1", 1), SimpleNamespace())
        header, payload = bytes(socket.output).split(b"\r\n\r\n", 1)
        return header, json.loads(payload)

    def test_http_catalog_has_no_cache(self):
        headers, payload = self.http()
        self.assertIn(b"200 OK", headers)
        self.assertIn(b"Cache-Control: no-store", headers)
        self.assertEqual(len(payload["scenarios"]), 2)

    def test_http_checks_origin_and_content_type(self):
        headers, _ = self.http("POST", {"Origin": "https://elsewhere.example"})
        self.assertIn(b"403", headers)
        headers, _ = self.http("POST", {"Content-Type": "text/plain"})
        self.assertIn(b"415", headers)
        headers, _ = self.http("POST", {"Content-Type": "application/json", "Content-Length": "999999"})
        self.assertIn(b"413", headers)

    def test_http_posts_return_checks_not_fake_success(self):
        body = json.dumps({"scenario": self.case, "workflows": ["overbroad"]}).encode()
        headers, payload = self.http("POST", {"Content-Type": "application/json", "Content-Length": str(len(body)), "Origin": "http://localhost"}, body)
        self.assertIn(b"200 OK", headers)
        self.assertFalse(payload["report"]["passed"])
        self.assertEqual(len(payload["report"]["results"][0]["failures"]), 2)


if __name__ == "__main__":
    unittest.main()
