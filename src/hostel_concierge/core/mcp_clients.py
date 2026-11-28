import os
from pathlib import Path

from agents.mcp import MCPServerStdio, create_static_tool_filter

from hostel_concierge.core.context import GuestContext
from hostel_concierge.core.config import APPROVAL_REQUIRED_TOOLS

PROJECT_ROOT = Path(__file__).resolve().parents[3]

SERVER_MODULE = "hostel_concierge.mcp_servers.hostel_server"

BOOKING_TOOLS = {
    "get_my_booking",
    "request_booking_action",
}

KITCHEN_TOOLS = {
    "get_menu_and_status",
    "place_order",
}

def _create_mcp_client(
    name: str,
    guest_context: GuestContext,
    allowed_tools: set[str],
) -> MCPServerStdio:
    # Pass trusted application context to the MCP server.
    server_env = os.environ.copy()
    server_env["HOSTEL_GUEST_ID"] = guest_context.guest_id
    server_env["HOSTEL_GUEST_ROOM"] = guest_context.room
    approval_policy = {
        tool_name: APPROVAL_REQUIRED_TOOLS[tool_name]
        for tool_name in allowed_tools
    }

    return MCPServerStdio(
        name=name,
        params={
            "command": "uv",
            "args": [
                "run",
                "--directory",
                str(PROJECT_ROOT),
                "python",
                "-m",
                SERVER_MODULE,
            ],
            "cwd": str(PROJECT_ROOT),
            "env": server_env,
        },
        cache_tools_list=True,
        tool_filter=create_static_tool_filter(
            allowed_tool_names=sorted(allowed_tools)
        ),
        require_approval=approval_policy,
    )


def create_booking_mcp_client(
    guest_context: GuestContext,
) -> MCPServerStdio:
    return _create_mcp_client(
        name="Booking MCP Server",
        guest_context=guest_context,
        allowed_tools=BOOKING_TOOLS,
    )


def create_kitchen_mcp_client(
    guest_context: GuestContext,
) -> MCPServerStdio:
    return _create_mcp_client(
        name="Kitchen MCP Server",
        guest_context=guest_context,
        allowed_tools=KITCHEN_TOOLS,
    )
