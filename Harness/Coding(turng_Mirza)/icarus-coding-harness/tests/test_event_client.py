import json
import unittest
from unittest.mock import Mock, patch

from icarus_harness.event_client import _NoRedirect, submit_execution_event


class ExecutionEventClientTests(unittest.TestCase):
    def test_submits_redacted_event_and_verifies_acknowledgement(self):
        run_id = "a" * 32
        response = Mock()
        response.status = 202
        response.read.return_value = json.dumps({
            "ok": True, "event_id": "E-" + "b" * 32,
            "run_id": run_id, "state": "pending", "created": True,
        }).encode()
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        opener = Mock()
        opener.open.return_value = response

        with (
            patch("icarus_harness.event_client.uuid4") as uuid4,
            patch("icarus_harness.event_client.urllib.request.build_opener", return_value=opener),
        ):
            uuid4.return_value.hex = "b" * 32
            result = submit_execution_event(
                "http://127.0.0.1:8000", "t" * 32, "T-abc123",
                run_id, "completed", "Finished; password=do-not-send",
            )

        self.assertEqual(result["state"], "pending")
        self.assertTrue(result["created"])
        request = opener.open.call_args.args[0]
        self.assertEqual(request.full_url, "http://127.0.0.1:8000/api/tasks/T-abc123/execution-events")
        self.assertEqual(request.get_header("Authorization"), "Bearer " + "t" * 32)
        payload = json.loads(request.data)
        self.assertEqual(payload["schema"], "icarus.execution-event.v1")
        self.assertNotIn("do-not-send", payload["summary"])

    def test_accepts_server_returned_original_event_id_on_idempotent_retry(self):
        run_id = "c" * 32
        response = Mock()
        response.status = 202
        response.read.return_value = json.dumps({
            "ok": True, "event_id": "E-" + "d" * 32,
            "run_id": run_id, "state": "pending", "created": False,
            "duplicate": True,
        }).encode()
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        opener = Mock()
        opener.open.return_value = response
        with (
            patch("icarus_harness.event_client.uuid4") as uuid4,
            patch("icarus_harness.event_client.urllib.request.build_opener", return_value=opener),
        ):
            uuid4.return_value.hex = "e" * 32
            result = submit_execution_event(
                "https://icarus.example", "t" * 32, "T-abc123",
                run_id, "completed", "Retry",
            )
        self.assertTrue(result["duplicate"])
        self.assertFalse(result["created"])
        self.assertEqual(result["event_id"], "E-" + "d" * 32)

    def test_rejects_non_loopback_plain_http(self):
        with self.assertRaisesRegex(ValueError, "HTTPS"):
            submit_execution_event(
                "http://example.com", "t" * 32, "T-abc123",
                "a" * 32, "completed", "Finished",
            )

    def test_rejects_short_token_before_network_access(self):
        with patch("icarus_harness.event_client.urllib.request.build_opener") as build:
            with self.assertRaisesRegex(ValueError, "32 characters"):
                submit_execution_event(
                    "https://icarus.example", "short", "T-abc123",
                    "a" * 32, "completed", "Finished",
                )
            build.assert_not_called()

    def test_redirect_handler_never_forwards_authorization(self):
        self.assertIsNone(_NoRedirect().redirect_request(
            Mock(), Mock(), 302, "Found", {}, "https://attacker.example/"
        ))


if __name__ == "__main__":
    unittest.main()
