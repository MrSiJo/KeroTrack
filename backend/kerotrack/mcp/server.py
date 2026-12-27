"""The MCP server and its tools.

The SDK reads real annotations, so this module must not postpone them with a
`__future__` import.
"""

import logging
from typing import Any

from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import BaseModel, ConfigDict, model_validator
from starlette.applications import Starlette
from starlette.datastructures import State


def build_server(state: State) -> MCPServer:
    """Build a new server. Its session manager can run only once.

    `state` is `app.state`. The lifespan fills it, so a tool must read it when
    it is called and never while the server is being built.
    """
    server = _new_server()

    @server.tool()
    def get_status() -> dict[str, Any]:
        """Oil level now and how fresh the reading is."""
        return {}

    # Last, because it changes only the tools that are already registered.
    refuse_unknown_arguments(server)
    return server


def build_mcp_app(server: MCPServer, allowed_hosts: str) -> Starlette:
    """Wrap the server as an ASGI app that answers on `/mcp` only."""
    names = [n.strip().lower() for n in allowed_hosts.split(",") if n.strip()]
    if allowed_hosts.strip() and not names:
        # Only commas: going on would turn the Host check off by accident.
        raise ValueError(
            "MCP_ALLOWED_HOSTS is set but holds no host name. "
            "Give a comma list of names, or leave it empty to accept any host."
        )
    # Always explicit: the SDK default accepts only localhost.
    security = TransportSecuritySettings(
        enable_dns_rebinding_protection=bool(names),
        allowed_hosts=[host for name in names for host in (name, f"{name}:*")],
    )
    return server.streamable_http_app(
        streamable_http_path="/mcp",
        stateless_http=True,
        json_response=True,
        transport_security=security,
    )


def refuse_unknown_arguments(server: MCPServer) -> None:
    """Make every registered tool refuse arguments it does not declare.

    The SDK drops them in silence, so a misspelt argument would give a
    confident answer to a different question.
    """
    for tool in server._tool_manager.list_tools():
        tool.fn_metadata.arg_model = _strict(tool.fn_metadata.arg_model)
        tool.parameters["additionalProperties"] = False


def _strict(model: type[BaseModel]) -> type[BaseModel]:
    accepted = [field.alias or name for name, field in model.model_fields.items()]

    class StrictArguments(model):
        model_config = ConfigDict(extra="forbid", title=model.__name__)

        @model_validator(mode="before")
        @classmethod
        def _name_the_unknown(cls, data: Any) -> Any:
            unknown = sorted(set(data) - set(accepted)) if isinstance(data, dict) else []
            if unknown:
                raise ValueError(
                    f"unknown argument {', '.join(unknown)}. "
                    f"Accepted: {', '.join(accepted) or 'no arguments'}"
                )
            return data

    return StrictArguments


def _new_server() -> MCPServer:
    """Create the SDK server without letting it set up logging.

    `MCPServer()` calls `logging.basicConfig`, which would add a second root
    handler beside the one from `configure_logging`.
    """
    root = logging.getLogger()
    handlers, level = root.handlers[:], root.level
    try:
        # Subscriptions are answered with an event stream that never ends, which
        # would hold up a stop of the whole app.
        return MCPServer("kerotrack", title="KeroTrack", subscriptions=False)
    finally:
        root.handlers[:] = handlers
        root.setLevel(level)
