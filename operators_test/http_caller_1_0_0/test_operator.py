"""http_caller automated tests.

Run: uv run pytest operators_test/http_caller_1_0_0/test_operator.py -v
"""

from __future__ import annotations

import base64
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from operators_test.utils import load_operator_main, operator_dir, output_param_ids


ROOT_DIR = Path(__file__).resolve().parents[2]
OPERATOR_DIR = operator_dir("http_caller_1_0_0", ROOT_DIR)


class HttpTestHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):  # noqa: A003
        return

    def _send_json(self, status_code: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_body(self) -> str:
        content_length = int(self.headers.get("Content-Length", "0"))
        if content_length <= 0:
            return ""
        return self.rfile.read(content_length).decode("utf-8")

    def do_GET(self):  # noqa: N802
        parsed = urlparse(self.path)
        query = {key: values[0] if len(values) == 1 else values for key, values in parse_qs(parsed.query).items()}

        if parsed.path == "/echo":
            self._send_json(
                200,
                {
                    "method": "GET",
                    "path": parsed.path,
                    "query": query,
                    "authorization": self.headers.get("Authorization", ""),
                    "x_api_key": self.headers.get("X-API-Key", ""),
                },
            )
            return

        if parsed.path == "/fail":
            self._send_json(404, {"error": "resource not found"})
            return

        if parsed.path == "/slow":
            time.sleep(2)
            self._send_json(200, {"ok": True})
            return

        self._send_json(200, {"path": parsed.path, "query": query})

    def do_POST(self):  # noqa: N802
        parsed = urlparse(self.path)
        body = self._read_body()

        if parsed.path == "/json":
            self._send_json(
                200,
                {
                    "method": "POST",
                    "content_type": self.headers.get("Content-Type", ""),
                    "body": json.loads(body) if body else None,
                },
            )
            return

        if parsed.path == "/form":
            self._send_json(
                200,
                {
                    "method": "POST",
                    "content_type": self.headers.get("Content-Type", ""),
                    "body": {key: values[0] if len(values) == 1 else values for key, values in parse_qs(body).items()},
                },
            )
            return

        if parsed.path == "/basic":
            self._send_json(
                200,
                {
                    "authorization": self.headers.get("Authorization", ""),
                },
            )
            return

        self._send_json(200, {"raw_body": body})

    def _echo_with_body(self, method: str):
        parsed = urlparse(self.path)
        body = self._read_body()
        self._send_json(200, {
            "method": method,
            "path": parsed.path,
            "content_type": self.headers.get("Content-Type", ""),
            "body": body,
        })

    def do_PUT(self):  # noqa: N802
        self._echo_with_body("PUT")

    def do_PATCH(self):  # noqa: N802
        self._echo_with_body("PATCH")

    def do_DELETE(self):  # noqa: N802
        self._echo_with_body("DELETE")


def _start_server() -> tuple[ThreadingHTTPServer, str]:
    server = ThreadingHTTPServer(("127.0.0.1", 0), HttpTestHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address
    return server, f"http://{host}:{port}"


def _load_main():
    return load_operator_main(OPERATOR_DIR)


def test_post_json_success():
    server, base_url = _start_server()
    try:
        main = _load_main()
        result = main.run(
            {
                "url": f"{base_url}/json",
                "method": "POST",
                "headers": "{\"X-Trace\":\"abc\"}",
                "query_params": "{}",
                "body": "{\"name\":\"test\",\"value\":123}",
                "body_type": "json",
                "timeout_seconds": 5,
            }
        )
        assert result["code"] == 200
        payload = json.loads(result["data"]["result"])
        assert result["data"]["status"] == 200
        assert payload["body"] == {"name": "test", "value": 123}
        assert payload["content_type"].startswith("application/json")
    finally:
        server.shutdown()
        server.server_close()


def test_get_query_params_and_bearer_auth():
    server, base_url = _start_server()
    try:
        main = _load_main()
        result = main.run(
            {
                "url": f"{base_url}/echo",
                "method": "GET",
                "query_params": "{\"q\":\"hello\"}",
                "headers": "{}",
                "body": "",
                "body_type": "raw",
                "auth_type": "bearer",
                "auth_config": {"auth_token": "secret-token"},
                "timeout_seconds": 5,
            }
        )
        assert result["code"] == 200
        payload = json.loads(result["data"]["result"])
        assert payload["query"]["q"] == "hello"
        assert payload["authorization"] == "Bearer secret-token"
    finally:
        server.shutdown()
        server.server_close()


def test_api_key_in_query_success():
    server, base_url = _start_server()
    try:
        main = _load_main()
        result = main.run(
            {
                "url": f"{base_url}/echo",
                "method": "GET",
                "query_params": "{}",
                "headers": "{}",
                "body": "",
                "body_type": "raw",
                "auth_type": "api_key",
                "auth_config": {
                    "auth_api_key_name": "token",
                    "auth_api_key_value": "api-123",
                    "auth_api_key_location": "query",
                },
                "timeout_seconds": 5,
            }
        )
        assert result["code"] == 200
        payload = json.loads(result["data"]["result"])
        assert payload["query"]["token"] == "api-123"
    finally:
        server.shutdown()
        server.server_close()


def test_form_urlencoded_success():
    server, base_url = _start_server()
    try:
        main = _load_main()
        result = main.run(
            {
                "url": f"{base_url}/form",
                "method": "POST",
                "query_params": "{}",
                "headers": "{}",
                "body": "{\"name\":\"alice\",\"age\":30}",
                "body_type": "form_urlencoded",
                "timeout_seconds": 5,
            }
        )
        assert result["code"] == 200
        payload = json.loads(result["data"]["result"])
        assert payload["body"] == {"name": "alice", "age": "30"}
        assert payload["content_type"].startswith("application/x-www-form-urlencoded")
    finally:
        server.shutdown()
        server.server_close()


def test_basic_auth_success():
    server, base_url = _start_server()
    try:
        main = _load_main()
        result = main.run(
            {
                "url": f"{base_url}/basic",
                "method": "POST",
                "query_params": "{}",
                "headers": "{}",
                "body": "",
                "body_type": "raw",
                "auth_type": "basic",
                "auth_config": {
                    "auth_username": "user1",
                    "auth_password": "pass1",
                },
                "timeout_seconds": 5,
            }
        )
        assert result["code"] == 200
        payload = json.loads(result["data"]["result"])
        expected = "Basic " + base64.b64encode(b"user1:pass1").decode("ascii")
        assert payload["authorization"] == expected
    finally:
        server.shutdown()
        server.server_close()


def test_invalid_headers_json_returns_400():
    main = _load_main()
    result = main.run(
        {
            "url": "http://127.0.0.1/echo",
            "method": "GET",
            "headers": "{bad json}",
            "query_params": "{}",
        }
    )
    assert result["code"] == 400
    assert "headers" in result["msg"]


def test_upstream_non_2xx_returns_500_and_data():
    server, base_url = _start_server()
    try:
        main = _load_main()
        result = main.run(
            {
                "url": f"{base_url}/fail",
                "method": "GET",
                "query_params": "{}",
                "headers": "{}",
                "body": "",
                "body_type": "raw",
                "timeout_seconds": 5,
            }
        )
        assert result["code"] == 500
        assert result["data"]["status"] == 404
        assert "HTTP 404" in result["msg"]
        assert "resource not found" in result["data"]["result"]
    finally:
        server.shutdown()
        server.server_close()


def test_timeout_returns_500():
    server, base_url = _start_server()
    try:
        main = _load_main()
        result = main.run(
            {
                "url": f"{base_url}/slow",
                "method": "GET",
                "query_params": "{}",
                "headers": "{}",
                "body": "",
                "body_type": "raw",
                "timeout_seconds": 1,
            }
        )
        assert result["code"] == 500
        assert result["data"]["status"] == 0
        assert result["data"]["error_message"]
    finally:
        server.shutdown()
        server.server_close()


def test_output_keys_match_operator_yml():
    server, base_url = _start_server()
    try:
        main = _load_main()
        result = main.run(
            {
                "url": f"{base_url}/echo",
                "method": "GET",
                "query_params": "{}",
                "headers": "{}",
                "timeout_seconds": 5,
            }
        )
        assert result["code"] == 200
        assert sorted(result["data"].keys()) == sorted(output_param_ids(OPERATOR_DIR))
    finally:
        server.shutdown()
        server.server_close()


# ---------------------------------------------------------------------------
# pytest fixture to simplify server lifecycle
# ---------------------------------------------------------------------------

import pytest  # noqa: E402


@pytest.fixture()
def http_server():
    server, base_url = _start_server()
    yield base_url
    server.shutdown()
    server.server_close()


# ---------------------------------------------------------------------------
# HTTP methods: PUT / PATCH / DELETE
# ---------------------------------------------------------------------------


def test_put_method(http_server):
    main = _load_main()
    result = main.run({
        "url": f"{http_server}/echo",
        "method": "PUT",
        "body": "{\"key\":\"value\"}",
        "body_type": "json",
        "timeout_seconds": 5,
    })
    assert result["code"] == 200
    payload = json.loads(result["data"]["result"])
    assert payload["method"] == "PUT"


def test_patch_method(http_server):
    main = _load_main()
    result = main.run({
        "url": f"{http_server}/echo",
        "method": "PATCH",
        "body": "{\"key\":\"updated\"}",
        "body_type": "json",
        "timeout_seconds": 5,
    })
    assert result["code"] == 200
    payload = json.loads(result["data"]["result"])
    assert payload["method"] == "PATCH"


def test_delete_method(http_server):
    main = _load_main()
    result = main.run({
        "url": f"{http_server}/echo",
        "method": "DELETE",
        "timeout_seconds": 5,
    })
    assert result["code"] == 200
    payload = json.loads(result["data"]["result"])
    assert payload["method"] == "DELETE"


# ---------------------------------------------------------------------------
# Body types: raw
# ---------------------------------------------------------------------------


def test_raw_body_type(http_server):
    main = _load_main()
    result = main.run({
        "url": f"{http_server}/raw",
        "method": "POST",
        "body": "plain text body",
        "body_type": "raw",
        "timeout_seconds": 5,
    })
    assert result["code"] == 200
    payload = json.loads(result["data"]["result"])
    assert payload["raw_body"] == "plain text body"


# ---------------------------------------------------------------------------
# Auth: API Key in header
# ---------------------------------------------------------------------------


def test_api_key_in_header_success(http_server):
    main = _load_main()
    result = main.run({
        "url": f"{http_server}/echo",
        "method": "GET",
        "auth_type": "api_key",
        "auth_config": {
            "auth_api_key_name": "X-API-Key",
            "auth_api_key_value": "secret-key-123",
            "auth_api_key_location": "header",
        },
        "timeout_seconds": 5,
    })
    assert result["code"] == 200
    payload = json.loads(result["data"]["result"])
    assert payload["x_api_key"] == "secret-key-123"


# ---------------------------------------------------------------------------
# Parameter validation errors (no server needed)
# ---------------------------------------------------------------------------


def test_empty_url_returns_400():
    main = _load_main()
    result = main.run({"url": "", "method": "GET"})
    assert result["code"] == 400
    assert "url" in result["msg"]


def test_invalid_method_returns_400():
    main = _load_main()
    result = main.run({"url": "http://example.com", "method": "OPTIONS"})
    assert result["code"] == 400
    assert "method" in result["msg"]


def test_bearer_missing_token_returns_400():
    main = _load_main()
    result = main.run({
        "url": "http://example.com",
        "method": "GET",
        "auth_type": "bearer",
        "auth_config": {"auth_token": ""},
    })
    assert result["code"] == 400
    assert "auth_token" in result["msg"]


def test_basic_missing_username_returns_400():
    main = _load_main()
    result = main.run({
        "url": "http://example.com",
        "method": "GET",
        "auth_type": "basic",
        "auth_config": {
            "auth_username": "",
            "auth_password": "pass",
        },
    })
    assert result["code"] == 400
    assert "auth_username" in result["msg"]


def test_basic_missing_password_returns_400():
    main = _load_main()
    result = main.run({
        "url": "http://example.com",
        "method": "GET",
        "auth_type": "basic",
        "auth_config": {
            "auth_username": "user",
            "auth_password": "",
        },
    })
    assert result["code"] == 400
    assert "auth_password" in result["msg"]


def test_api_key_missing_name_returns_400():
    main = _load_main()
    result = main.run({
        "url": "http://example.com",
        "method": "GET",
        "auth_type": "api_key",
        "auth_config": {
            "auth_api_key_name": "",
            "auth_api_key_value": "val",
        },
    })
    assert result["code"] == 400
    assert "auth_api_key_name" in result["msg"]


def test_api_key_missing_value_returns_400():
    main = _load_main()
    result = main.run({
        "url": "http://example.com",
        "method": "GET",
        "auth_type": "api_key",
        "auth_config": {
            "auth_api_key_name": "key",
            "auth_api_key_value": "",
        },
    })
    assert result["code"] == 400
    assert "auth_api_key_value" in result["msg"]


def test_none_auth_accepts_empty_auth_config(monkeypatch):
    main = _load_main()
    captured = {}

    def fake_http_request(**kwargs):
        captured.update(kwargs)
        return {
            "status": 200,
            "result": "{\"ok\":true}",
            "total_time": 0.01,
            "response_size": 11,
            "response_headers": "{}",
            "final_url": kwargs["url"],
            "error_message": "",
        }

    monkeypatch.setattr(main, "http_request", fake_http_request)
    result = main.run({
        "url": "http://example.com/echo",
        "method": "GET",
        "auth_type": "none",
        "auth_config": {},
        "timeout_seconds": 5,
    })
    assert result["code"] == 200
    assert captured["auth_config"] == {}


def test_invalid_auth_config_type_returns_400():
    main = _load_main()
    result = main.run({
        "url": "http://example.com",
        "method": "GET",
        "auth_type": "bearer",
        "auth_config": [],
    })
    assert result["code"] == 400
    assert "auth_config" in result["msg"]


def test_invalid_json_body_returns_400():
    main = _load_main()
    result = main.run({
        "url": "http://example.com",
        "method": "POST",
        "body": "{not valid json}",
        "body_type": "json",
    })
    assert result["code"] == 400
    assert "body" in result["msg"]


# ---------------------------------------------------------------------------
# Timeout validation
# ---------------------------------------------------------------------------


def test_timeout_float_accepted(http_server):
    main = _load_main()
    result = main.run({
        "url": f"{http_server}/echo",
        "method": "GET",
        "timeout_seconds": 5.0,
    })
    assert result["code"] == 200


def test_timeout_zero_returns_400():
    main = _load_main()
    result = main.run({"url": "http://example.com", "method": "GET", "timeout_seconds": 0})
    assert result["code"] == 400
    assert "timeout_seconds" in result["msg"]


def test_timeout_over_300_returns_400():
    main = _load_main()
    result = main.run({"url": "http://example.com", "method": "GET", "timeout_seconds": 301})
    assert result["code"] == 400
    assert "timeout_seconds" in result["msg"]


# ---------------------------------------------------------------------------
# Schema consistency: param errors should still return full output structure
# ---------------------------------------------------------------------------


def test_param_error_data_matches_output_schema():
    main = _load_main()
    result = main.run({"url": "", "method": "GET"})
    assert result["code"] == 400
    assert sorted(result["data"].keys()) == sorted(output_param_ids(OPERATOR_DIR))
