
import pytest

from hostel_concierge.core.context import create_demo_guest_context
from hostel_concierge.core.mcp_clients import (
    BOOKING_TOOLS,
    KITCHEN_TOOLS,
    create_booking_mcp_client,
    create_kitchen_mcp_client,
)


@pytest.mark.asyncio
async def test_booking_specialist_only_gets_booking_tools():
    context = create_demo_guest_context()
    server = create_booking_mcp_client(context)

    async with server:
        tools = await server.list_tools()
        visible_names = {tool.name for tool in tools}

        assert visible_names == BOOKING_TOOLS
        assert visible_names.isdisjoint(KITCHEN_TOOLS)

        booking_tool = next(
            tool for tool in tools if tool.name == "get_my_booking"
        )
        assert not booking_tool.inputSchema.get("properties")

        result = await server.call_tool(
            "get_my_booking",
            {"guest_id": "G002", "room": "204"},
        )
        assert result.isError or any(
            '"room": "305"' in item.text
            for item in result.content
            if hasattr(item, "text")
        )


@pytest.mark.asyncio
async def test_kitchen_specialist_only_gets_kitchen_tools():
    context = create_demo_guest_context()
    server = create_kitchen_mcp_client(context)

    async with server:
        tools = await server.list_tools()
        visible_names = {tool.name for tool in tools}

        assert visible_names == KITCHEN_TOOLS
        assert visible_names.isdisjoint(BOOKING_TOOLS)

        kitchen_tools = {tool.name: tool for tool in tools}
        assert (
            server._get_needs_approval_for_tool(
                kitchen_tools["get_menu_and_status"],
                agent=None,
            )
            is False
        )
        assert (
            server._get_needs_approval_for_tool(
                kitchen_tools["place_order"],
                agent=None,
            )
            is True
        )

        result = await server.call_tool("get_menu_and_status", {})
        assert not result.isError
        assert any(
            '"kitchen_hours"' in item.text
            for item in result.content
            if hasattr(item, "text")
        )
