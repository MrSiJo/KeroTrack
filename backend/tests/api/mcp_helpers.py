"""The app with MCP on, and a way to call its tools, for the MCP tests."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import ExitStack
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from kerotrack.mcp.tokens import TokenStore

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


def mcp_headers(token: str | None = None, **extra: str) -> dict[str, str]:
    headers = {"Accept": "application/json, text/event-stream", **extra}
    if token is not None:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def call(client: TestClient, token: str, tool: str, args: dict) -> dict:
    """Call one tool and return the JSON-RPC result."""
    resp = client.post(
        "/mcp",
        headers=mcp_headers(token),
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": tool, "arguments": args},
        },
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["result"]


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
