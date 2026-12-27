"""The door to the MCP endpoint: no valid bearer token, no entry.

`McpGate` is the outermost layer the app adds, so `/mcp` never reaches the
session, login or CSRF layers and a web login never opens it. The MCP app is
not mounted on the main app, so this gate is the only way in.
"""

from __future__ import annotations

import logging
import re

from starlette.concurrency import run_in_threadpool
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from kerotrack.mcp.tokens import TokenStore

logger = logging.getLogger(__name__)

_PATHS = frozenset({"/mcp", "/mcp/"})
# One space, then visible ASCII only. Anything else is refused, not repaired.
_BEARER = re.compile(rb"(?i:bearer) ([!-~]+)")


def _bearer_token(scope: Scope) -> str | None:
    values = [v for k, v in scope["headers"] if k.lower() == b"authorization"]
    if len(values) != 1:
        return None
    match = _BEARER.fullmatch(values[0])
    return match.group(1).decode("ascii") if match else None


class McpGate:
    def __init__(self, app: ASGIApp, *, mcp_app: ASGIApp, store: TokenStore) -> None:
        self._app = app
        self._mcp_app = mcp_app
        self._store = store

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        # The server has already decoded percent escapes in `path`.
        if scope["type"] != "http" or scope["path"] not in _PATHS:
            await self._app(scope, receive, send)
            return
        if not await self._allowed(scope):
            refusal = JSONResponse(
                {"error": "unauthorized"},
                status_code=401,
                headers={"WWW-Authenticate": 'Bearer realm="mcp"'},
            )
            await refusal(scope, receive, send)
            return
        # One spelling for the MCP app, so the slash never causes a redirect.
        inner = dict(scope, path="/mcp", raw_path=b"/mcp")
        await self._mcp_app(inner, receive, send)

    async def _allowed(self, scope: Scope) -> bool:
        try:
            token = _bearer_token(scope)
            if token is None:
                return False
            # The store reads a file, so it runs off the event loop.
            return await run_in_threadpool(self._store.verify, token) is not None
        except Exception as exc:  # noqa: BLE001 : any problem means no entry
            # The type only: a message could quote the token.
            logger.error("MCP token check failed (%s)", type(exc).__name__)
            return False
