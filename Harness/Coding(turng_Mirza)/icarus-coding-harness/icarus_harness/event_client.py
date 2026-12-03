"""Authenticated client for submitting Coding Harness suggestions to ICARUS."""
from __future__ import annotations

import json
import re
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from .training_data import redact_text


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Never forward the bearer token to a redirect target."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def submit_execution_event(
    base_url: str,
    token: str,
    task_id: str,
    run_id: str,
    run_status: str,
    summary: str,
    *,
    timeout: float = 10.0,
) -> dict[str, Any]:
    """Submit one redacted, idempotent result suggestion to the native Task API."""
    if not isinstance(token, str) or len(token) < 32:
        raise ValueError("ICARUS event token must contain at least 32 characters")
    if not isinstance(task_id, str) or not 3 <= len(task_id) <= 128:
        raise ValueError("task_id must contain 3 to 128 characters")
    if not isinstance(run_id, str) or re.fullmatch(r"[a-f0-9]{32}", run_id) is None:
        raise ValueError("run_id must be a 32-character lowercase UUID hex value")
    if run_status not in {"completed", "step_limit"}:
        raise ValueError("Only completed or step-limited runs can be submitted")
    if not isinstance(summary, str):
        raise ValueError("Execution summary must be text")

    parsed = urllib.parse.urlsplit(base_url)
    host = (parsed.hostname or "").lower()
    loopback_http = parsed.scheme == "http" and host in {"localhost", "127.0.0.1", "::1"}
    if (
        parsed.scheme != "https" and not loopback_http
        or not host
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("Task API URL must use HTTPS (HTTP is allowed only for loopback)")
    try:
        _ = parsed.port
    except ValueError as exc:
        raise ValueError("Task API URL has an invalid port") from exc

    event_id = "E-" + uuid4().hex
    proposed_status = "completed" if run_status == "completed" else "in_progress"
    payload = {
        "schema": "icarus.execution-event.v1",
        "event_id": event_id,
        "task_id": task_id,
        "run_id": run_id,
        "run_status": run_status,
        "proposed_status": proposed_status,
        "summary": redact_text(summary, 1000),
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    path = f"/api/tasks/{urllib.parse.quote(task_id, safe='')}/execution-events"
    url = urllib.parse.urlunsplit((
        parsed.scheme, parsed.netloc, parsed.path.rstrip("/") + path, "", ""
    ))
    request = urllib.request.Request(
        url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )
    opener = urllib.request.build_opener(_NoRedirect())
    try:
        with opener.open(request, timeout=timeout) as response:
            if response.status != 202:
                raise RuntimeError(f"Task API returned unexpected HTTP status {response.status}")
            result = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"Task API rejected execution event (HTTP {exc.code})") from None
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Task API connection failed: {type(exc.reason).__name__}") from None
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise RuntimeError("Task API returned an invalid response") from None

    response_event_id = result.get("event_id") if isinstance(result, dict) else None
    created = result.get("created") is True if isinstance(result, dict) else False
    duplicate = result.get("duplicate") is True if isinstance(result, dict) else False
    if (
        not isinstance(result, dict)
        or result.get("ok") is not True
        or result.get("run_id") != run_id
        or not isinstance(response_event_id, str)
        or re.fullmatch(r"E-[a-f0-9]{32}", response_event_id) is None
        or (created and response_event_id != event_id)
        or (created == duplicate)
    ):
        raise RuntimeError("Task API response did not confirm the submitted event")
    return {
        "event_id": response_event_id,
        "run_id": run_id,
        "state": result.get("state"),
        "created": result.get("created") is True,
        "duplicate": result.get("duplicate") is True,
    }
