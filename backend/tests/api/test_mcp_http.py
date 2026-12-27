"""The MCP endpoint over HTTP: the token gate, the Host check and the wiring."""

from __future__ import annotations

import logging
import os
import secrets
import subprocess
import sys
from collections.abc import Callable, Iterator
from contextlib import ExitStack
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from kerotrack.mcp.tokens import TokenStore

PATHS = ["/mcp", "/mcp/"]
INITIALIZE = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {
        "protocolVersion": "2025-06-18",
        "capabilities": {},
        "clientInfo": {"name": "test", "version": "1"},
    },
}


def _headers(token: str | None = None, **extra: str) -> dict[str, str]:
    headers = {"Accept": "application/json, text/event-stream", **extra}
    if token is not None:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def call(client: TestClient, token: str, tool: str, args: dict) -> dict:
    """Call one tool and return the JSON-RPC result."""
    resp = client.post(
        "/mcp",
        headers=_headers(token),
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": tool, "arguments": args},
        },
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["result"]


def _assert_refused(resp) -> None:
    assert resp.status_code == 401
    assert resp.json() == {"error": "unauthorized"}
    assert resp.headers["www-authenticate"] == 'Bearer realm="mcp"'


@pytest.fixture
def start(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> Iterator[Callable[..., TestClient]]:
    """Start the app with the given environment variables on top of the basics."""
    from kerotrack.bootstrap import reset_bootstrap_cache
    from kerotrack.main import create_app

    with ExitStack() as stack:

        def _start(*, root_path: str = "", **env: str) -> TestClient:
            db = tmp_path / "mcp.db"
            monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{db.as_posix()}")
            monkeypatch.setenv("APP_SECRET_KEY", "0" * 64)
            monkeypatch.setenv("SESSION_COOKIE_SECURE", "false")
            for name in ("MCP_TOKEN_FILE", "MCP_SERVER_NAME", "MCP_ALLOWED_HOSTS"):
                monkeypatch.delenv(name, raising=False)
            for name, value in env.items():
                monkeypatch.setenv(name, value)
            reset_bootstrap_cache()
            stack.callback(reset_bootstrap_cache)
            app = create_app()
            app.state.limiter.enabled = False
            stack.callback(setattr, app.state.limiter, "enabled", True)
            return stack.enter_context(TestClient(app, root_path=root_path))

        yield _start


@pytest.fixture
def token_file(tmp_path: Path) -> Path:
    return tmp_path / "tokens.json"


@pytest.fixture
def token(token_file: Path) -> str:
    return TokenStore(token_file, "kerotrack").add("test")


@pytest.fixture
def mcp_client(
    start: Callable[..., TestClient], token_file: Path, token: str
) -> tuple[TestClient, str]:
    return start(MCP_TOKEN_FILE=str(token_file)), token


# ------------------------------------------------------------------ MCP is off


@pytest.mark.parametrize("path", PATHS)
def test_off_by_default(start: Callable[..., TestClient], path: str) -> None:
    client = start()
    assert client.get(path).status_code == 404
    assert client.post(path, json=INITIALIZE).status_code == 404


def test_sdk_is_not_imported_when_off(tmp_path: Path) -> None:
    code = (
        "import sys; from kerotrack.main import create_app; create_app(); "
        "sys.exit('mcp' in sys.modules)"
    )
    env = {k: v for k, v in os.environ.items() if not k.startswith("MCP_")}
    env["APP_SECRET_KEY"] = "0" * 64
    env["PYTHONPATH"] = str(Path(__file__).parents[2])
    done = subprocess.run(
        [sys.executable, "-c", code],
        check=False,
        env=env,
        cwd=tmp_path,
        capture_output=True,
    )
    assert done.returncode == 0, done.stderr


# -------------------------------------------------------------------- the gate


@pytest.mark.parametrize("path", PATHS)
def test_requires_token(mcp_client: tuple[TestClient, str], path: str) -> None:
    client, _ = mcp_client
    for value in (None, "Basic x", "Bearer", "Bearer wrong"):
        headers = _headers() if value is None else _headers(Authorization=value)
        _assert_refused(client.post(path, headers=headers, json=INITIALIZE))
        _assert_refused(client.get(path, headers=headers))


@pytest.mark.parametrize("method", ["HEAD", "OPTIONS", "PUT", "DELETE"])
def test_every_method_is_gated(mcp_client: tuple[TestClient, str], method: str) -> None:
    client, _ = mcp_client
    assert client.request(method, "/mcp").status_code == 401


@pytest.mark.parametrize("path", PATHS)
@pytest.mark.parametrize("method", ["GET", "HEAD", "OPTIONS", "PUT", "PATCH", "DELETE"])
def test_only_post_is_served(
    mcp_client: tuple[TestClient, str], method: str, path: str
) -> None:
    """A GET would open an event stream that never ends and holds up a stop."""
    client, token = mcp_client
    resp = client.request(method, path, headers=_headers(token))
    assert resp.status_code == 405
    assert resp.headers["allow"] == "POST"
    if method != "HEAD":
        assert resp.json() == {"error": "method_not_allowed"}


def test_odd_authorization_headers_are_refused(
    mcp_client: tuple[TestClient, str],
) -> None:
    client, token = mcp_client
    good = f"Bearer {token}".encode()
    raw = token.encode()
    cases: list[list[bytes]] = [
        [good, good],
        [good, b"Bearer wrong"],
        [b"Basic x", good],
        [b""],
        [raw],
        [b"Bearer" + raw],
        [b"Bearer  " + raw],
        [b"Bearer\t" + raw],
        [b" " + good],
        [good + b" "],
        [good + b"\n"],
        [good + b" extra"],
        [good + b", " + good],
        [b"Bearer \xff\xfe" + raw],
        [good + b"\xe9"],
        [good + b"\x00"],
    ]
    for values in cases:
        headers = [(b"accept", b"application/json, text/event-stream")]
        headers += [(b"authorization", v) for v in values]
        _assert_refused(client.post("/mcp", headers=headers, json=INITIALIZE))


@pytest.mark.parametrize("scheme", ["bearer", "BEARER"])
def test_scheme_is_case_insensitive(
    mcp_client: tuple[TestClient, str], scheme: str
) -> None:
    client, token = mcp_client
    headers = _headers(Authorization=f"{scheme} {token}")
    assert client.post("/mcp", headers=headers, json=INITIALIZE).status_code == 200


def test_failing_check_is_refused_and_never_logs_the_token(
    mcp_client: tuple[TestClient, str],
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    client, token = mcp_client

    def boom(self: TokenStore, value: str) -> str:
        raise RuntimeError(f"secret detail {value}")

    monkeypatch.setattr(TokenStore, "verify", boom)
    with caplog.at_level(logging.DEBUG):
        resp = client.post("/mcp", headers=_headers(token), json=INITIALIZE)
    _assert_refused(resp)
    assert "RuntimeError" in caplog.text
    assert token not in caplog.text
    assert "secret detail" not in caplog.text


def test_session_cookie_is_not_enough(mcp_client: tuple[TestClient, str]) -> None:
    client, _ = mcp_client
    body = {"username": "admin", "password": secrets.token_urlsafe(16)}
    client.post("/api/setup", json=body)
    assert client.post("/api/auth/login", json=body).status_code == 200
    assert client.get("/api/auth/me").status_code == 200
    _assert_refused(client.post("/mcp", headers=_headers(), json=INITIALIZE))


def test_missing_token_file_is_401(
    start: Callable[..., TestClient], tmp_path: Path
) -> None:
    client = start(MCP_TOKEN_FILE=str(tmp_path / "absent.json"))
    _assert_refused(client.post("/mcp", headers=_headers("x"), json=INITIALIZE))


def test_revoked_token_stops_at_once(
    mcp_client: tuple[TestClient, str], token_file: Path
) -> None:
    client, token = mcp_client
    assert not call(client, token, "get_status", {}).get("isError")
    TokenStore(token_file, "kerotrack").revoke("test")
    _assert_refused(client.post("/mcp", headers=_headers(token), json=INITIALIZE))


def test_token_scope_uses_the_configured_name(
    start: Callable[..., TestClient], token_file: Path, token: str
) -> None:
    client = start(MCP_TOKEN_FILE=str(token_file), MCP_SERVER_NAME="other")
    _assert_refused(client.post("/mcp", headers=_headers(token), json=INITIALIZE))


# -------------------------------------------------------------- other spellings


@pytest.mark.parametrize("path", ["/%6dcp", "/mcp%2F", "/%6Dcp/", "/mcp?x=1"])
def test_encoded_spellings_are_gated(
    mcp_client: tuple[TestClient, str], path: str
) -> None:
    client, _ = mcp_client
    _assert_refused(client.post(path, headers=_headers(), json=INITIALIZE))


@pytest.mark.parametrize(
    "path", ["/mcpx", "/mcp/x", "/mcp//", "/MCP", "/mcp%20", "/mcp;x", "/mcp%00"]
)
def test_other_spellings_do_not_exist(
    mcp_client: tuple[TestClient, str], path: str
) -> None:
    client, token = mcp_client
    resp = client.post(path, headers=_headers(token), json=INITIALIZE)
    assert resp.status_code == 404


@pytest.mark.parametrize(
    ("root_path", "path", "without", "with_token"),
    [
        ("/kt", "/mcp", 401, 200),
        ("/kt", "/mcp/", 401, 200),
        ("/kt", "/kt/mcp", 404, 404),
        ("/kt", "/kt/mcp/", 404, 404),
        # The MCP app takes the prefix off `/mcp`, finds nothing left and says 404.
        ("/mcp", "/mcp", 401, 404),
        ("/mcp", "/mcp/", 401, 404),
        ("/mcp", "/mcp/mcp", 404, 404),
        ("/mcp", "/mcp/mcp/", 404, 404),
    ],
)
def test_root_path_is_no_way_round(
    start: Callable[..., TestClient],
    token_file: Path,
    token: str,
    root_path: str,
    path: str,
    without: int,
    with_token: int,
) -> None:
    client = start(root_path=root_path, MCP_TOKEN_FILE=str(token_file))
    resp = client.post(path, headers=_headers(), json=INITIALIZE)
    assert resp.status_code == without
    resp = client.post(path, headers=_headers(token), json=INITIALIZE)
    assert resp.status_code == with_token


def test_other_routes_untouched(mcp_client: tuple[TestClient, str]) -> None:
    client, _ = mcp_client
    assert client.get("/mcpx").status_code == 404
    assert client.get("/api/health").status_code == 200
    assert client.get("/api/status").status_code == 401


# ---------------------------------------------------------------- the MCP server


@pytest.mark.parametrize("path", PATHS)
def test_initialize(mcp_client: tuple[TestClient, str], path: str) -> None:
    client, token = mcp_client
    resp = client.post(
        path, headers=_headers(token), json=INITIALIZE, follow_redirects=False
    )
    assert resp.status_code == 200
    assert resp.json()["result"]["serverInfo"]["name"] == "kerotrack"


def test_host_allowlist(
    start: Callable[..., TestClient], token_file: Path, token: str
) -> None:
    client = start(MCP_TOKEN_FILE=str(token_file), MCP_ALLOWED_HOSTS="oil.example")

    def post(host: str, tok: str | None) -> int:
        headers = _headers(tok, Host=host)
        return client.post("/mcp", headers=headers, json=INITIALIZE).status_code

    assert post("oil.example", token) == 200
    assert post("oil.example:8840", token) == 200
    assert post("evil.example", token) == 421
    assert post("oil.example.evil.example", token) == 421
    # The token is checked before the Host header.
    assert post("evil.example", None) == 401


def test_host_allowlist_takes_a_comma_list(
    start: Callable[..., TestClient], token_file: Path, token: str
) -> None:
    client = start(
        MCP_TOKEN_FILE=str(token_file), MCP_ALLOWED_HOSTS=" a.example , ,b.example,"
    )
    for host, status in (("a.example", 200), ("b.example:1", 200), ("", 421)):
        headers = _headers(token, Host=host)
        resp = client.post("/mcp", headers=headers, json=INITIALIZE)
        assert resp.status_code == status, host


def test_host_allowlist_ignores_case(
    start: Callable[..., TestClient], token_file: Path, token: str
) -> None:
    client = start(MCP_TOKEN_FILE=str(token_file), MCP_ALLOWED_HOSTS="Oil.Example")
    for host in ("oil.example", "OIL.example", "OIL.example:8840"):
        headers = _headers(token, Host=host)
        resp = client.post("/mcp", headers=headers, json=INITIALIZE)
        assert resp.status_code == 200, host


@pytest.mark.parametrize("value", [",", " , ", ",,"])
def test_host_allowlist_without_names_stops_the_start(
    start: Callable[..., TestClient], token_file: Path, value: str
) -> None:
    with pytest.raises(ValueError, match="MCP_ALLOWED_HOSTS"):
        start(MCP_TOKEN_FILE=str(token_file), MCP_ALLOWED_HOSTS=value)


def test_blank_host_allowlist_counts_as_empty(
    start: Callable[..., TestClient], token_file: Path, token: str
) -> None:
    client = start(MCP_TOKEN_FILE=str(token_file), MCP_ALLOWED_HOSTS="  ")
    resp = client.post("/mcp", headers=_headers(token), json=INITIALIZE)
    assert resp.status_code == 200


def test_empty_host_allowlist_accepts_any_host(
    mcp_client: tuple[TestClient, str],
) -> None:
    client, token = mcp_client
    resp = client.post("/mcp", headers=_headers(token), json=INITIALIZE)
    assert resp.request.headers["host"] == "testserver"
    assert resp.status_code == 200


def test_subscriptions_are_refused(mcp_client: tuple[TestClient, str]) -> None:
    """The newer protocol answers this with a stream that never ends."""
    client, token = mcp_client
    version = "2026-07-28"
    headers = _headers(token)
    headers |= {
        "MCP-Protocol-Version": version,
        "Mcp-Method": "subscriptions/listen",
    }
    body = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "subscriptions/listen",
        "params": {
            "notifications": {"toolsListChanged": True},
            "_meta": {
                "io.modelcontextprotocol/protocolVersion": version,
                "io.modelcontextprotocol/clientInfo": {"name": "t", "version": "1"},
                "io.modelcontextprotocol/clientCapabilities": {},
            },
        },
    }
    resp = client.post("/mcp", headers=headers, json=body)
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == -32601


def test_unknown_argument_refused(mcp_client: tuple[TestClient, str]) -> None:
    client, token = mcp_client
    result = call(client, token, "get_status", {"dayz": 1})
    assert result["isError"] is True
    assert "dayz" in result["content"][0]["text"]


def test_refusal_names_the_accepted_arguments() -> None:
    from mcp.server.mcpserver import MCPServer

    from kerotrack.mcp.server import refuse_unknown_arguments

    server = MCPServer("t")

    @server.tool()
    def usage(days: int = 30, group: str = "day") -> dict:
        return {}

    refuse_unknown_arguments(server)
    (tool,) = server._tool_manager.list_tools()
    assert tool.parameters["additionalProperties"] is False
    assert tool.fn_metadata.validate_arguments({"days": 7}) == {
        "days": 7,
        "group": "day",
    }
    with pytest.raises(ValueError, match="dayz.*days, group"):
        tool.fn_metadata.validate_arguments({"dayz": 1})


# --------------------------------------------------------------------- logging


def test_logging_not_duplicated(
    start: Callable[..., TestClient],
    token_file: Path,
    token: str,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    root = logging.getLogger()
    level = root.level
    # pytest puts its own handlers on the root logger, which would hide the fault.
    with monkeypatch.context() as patch:
        patch.setattr(root, "handlers", [])
        try:
            start(MCP_TOKEN_FILE=str(token_file))
            logging.getLogger("kerotrack.test").warning("only once please")
            assert [h.name for h in root.handlers] == ["kerotrack-root"]
        finally:
            root.setLevel(level)
    assert capsys.readouterr().err.count("only once please") == 1


def test_a_call_adds_no_info_log_line(
    mcp_client: tuple[TestClient, str], caplog: pytest.LogCaptureFixture
) -> None:
    client, token = mcp_client
    caplog.clear()
    call(client, token, "get_status", {})
    assert [r for r in caplog.records if r.name.startswith("mcp.")] == []


def test_building_the_server_leaves_the_root_logger_alone(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from starlette.datastructures import State

    from kerotrack.mcp.server import build_server

    root = logging.getLogger()
    level = root.level
    with monkeypatch.context() as patch:
        patch.setattr(root, "handlers", [])
        try:
            root.setLevel(logging.ERROR)
            build_server(State())
            assert root.handlers == []
            assert root.level == logging.ERROR
        finally:
            root.setLevel(level)
