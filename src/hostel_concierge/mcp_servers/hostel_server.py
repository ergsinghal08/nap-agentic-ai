
import os
from datetime import datetime
from typing import Literal
from zoneinfo import ZoneInfo

from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel, Field

from hostel_concierge.core.context import (
    GuestContext,
    create_guest_context,
)
from hostel_concierge.core.data_store import (
    execute_order,
    get_all_menu_items,
    get_guest_by_id,
    get_kitchen_hours,
    update_guest_status,
)

load_dotenv()

class OrderItemRequest(BaseModel):
    """One item requested by the guest."""

    item_name: str = Field(
        description="Name of the food item from the menu"
    )

    quantity: int = Field(
        gt=0,
        description="Number of units requested"
    )


def create_mcp_server(context: GuestContext) -> FastMCP:
    """
    Create the hostel MCP server using trusted guest context.

    Guest identity is captured by the application, not supplied
    as an argument by the AI model.
    """

    mcp = FastMCP("Hostel Concierge MCP Server")

    # --------------------------------------------------
    # TOOL 1: GET MY BOOKING
    # --------------------------------------------------

    @mcp.tool()
    def get_my_booking() -> dict:
        """
        Retrieve the booking details of the authenticated guest.

        The guest ID is obtained from trusted application context.
        The model cannot supply or change the guest ID.
        """

        guest = get_guest_by_id(context.guest_id)

        if guest is None:
            return {
                "success": False,
                "message": "Booking not found."
            }

        return {
            "success": True,
            "guest_name": guest["name"],
            "room": context.room,
            "check_in_date": guest["check_in_date"],
            "check_out_date": guest["check_out_date"],
            "status": guest["status"]
        }

    # --------------------------------------------------
    # TOOL 2: REQUEST BOOKING ACTION
    # --------------------------------------------------

    @mcp.tool()
    def request_booking_action(
        action: Literal["check-in", "check-out"],
        requested_datetime: str,
    ) -> dict:
        """
        Execute a validated check-in or checkout action.

        MCP approval is enforced by the application before this
        function is called. The function must never ask the model
        or guest to approve the action itself.
        """

        guest = get_guest_by_id(context.guest_id)

        if guest is None:
            return {
                "success": False,
                "execution_status": "not_executed",
                "message": "Booking not found.",
            }

        try:
            requested_time = datetime.fromisoformat(requested_datetime)
        except ValueError:
            return {
                "success": False,
                "execution_status": "not_executed",
                "message": "Invalid date/time. Use ISO 8601 format.",
            }

        if action == "check-in":
            if guest["status"] != "booked":
                return {
                    "success": False,
                    "execution_status": "not_executed",
                    "message": (
                        "Check-in is not allowed. "
                        f"Current booking status: {guest['status']}."
                    ),
                }

            if requested_time.date().isoformat() != guest["check_in_date"]:
                return {
                    "success": False,
                    "execution_status": "not_executed",
                    "message": (
                        "Requested check-in date does not "
                        "match the booking check-in date."
                    ),
                }

            new_status = "checked-in"

        elif action == "check-out":
            if guest["status"] != "checked-in":
                return {
                    "success": False,
                    "execution_status": "not_executed",
                    "message": (
                        "Checkout is not allowed. "
                        f"Current booking status: {guest['status']}."
                    ),
                }

            if requested_time.date().isoformat() != guest["check_out_date"]:
                return {
                    "success": False,
                    "execution_status": "not_executed",
                    "message": (
                        "Requested checkout date does not "
                        "match the booking checkout date."
                    ),
                }

            new_status = "checked-out"

        else:
            return {
                "success": False,
                "execution_status": "not_executed",
                "message": "Unsupported booking action.",
            }

        try:
            updated_guest = update_guest_status(
                guest_id=context.guest_id,
                new_status=new_status,
            )
        except (OSError, ValueError) as error:
            return {
                "success": False,
                "execution_status": "failed",
                "message": f"Could not update the booking: {error}",
            }

        if updated_guest is None:
            return {
                "success": False,
                "execution_status": "failed",
                "message": "Booking could not be updated.",
            }

        return {
            "success": True,
            "approval_required": False,
            "execution_status": "executed",
            "action": action,
            "guest_name": updated_guest["name"],
            "room": context.room,
            "requested_datetime": requested_time.isoformat(
                sep=" ",
                timespec="minutes",
            ),
            "message": (
                f"{action.capitalize()} completed successfully "
                f"for room {context.room}."
            ),
        }

    # --------------------------------------------------
    # TOOL 3: GET MENU AND KITCHEN STATUS
    # --------------------------------------------------

    @mcp.tool()
    def get_menu_and_status() -> dict:
        """
        Retrieve the menu, stock availability and kitchen status.
        """
        hours_data = get_kitchen_hours()

        timezone = ZoneInfo(hours_data["timezone"])

        current_time = datetime.now(timezone).time()

        meals = hours_data["meals"]

        open_meals = []

        for meal in meals:
            opening = datetime.strptime(
                meal["opening_time"], "%H:%M"
            ).time()

            closing = datetime.strptime(
                meal["closing_time"], "%H:%M"
            ).time()

            if opening <= current_time < closing:
                open_meals.append(meal["meal"])

        return {
            "success": True,
            "current_time": datetime.now(timezone).strftime(
                "%Y-%m-%d %H:%M:%S"
            ),
            "timezone": hours_data["timezone"],
            "is_open": len(open_meals) > 0,
            "open_meals": open_meals,
            "kitchen_hours": meals,
            "menu": get_all_menu_items()
        }

    # --------------------------------------------------
    # TOOL 4: PLACE ORDER
    # --------------------------------------------------

    
    @mcp.tool()
    def place_order(
        items: list[OrderItemRequest],
    ) -> dict:
        """
        Execute an order after the application has obtained guest approval.

        Rechecks kitchen hours and stock before saving the order.
        Deducts stock only when the order is successfully persisted.
        """
        hours_data = get_kitchen_hours()
        timezone = ZoneInfo(hours_data["timezone"])
        now = datetime.now(timezone)
        current_time = now.time()

        is_open = any(
            datetime.strptime(
                meal["opening_time"], "%H:%M"
            ).time()
            <= current_time
            <
            datetime.strptime(
                meal["closing_time"], "%H:%M"
            ).time()
            for meal in hours_data["meals"]
        )

        if not is_open:
            return {
                "success": False,
                "execution_status": "not_executed",
                "message": "Kitchen is currently closed.",
            }

        menu = get_all_menu_items()
        requested_items = []
        seen_items = {}

        for requested_item in items:
            matching_item = next(
                (
                    item for item in menu
                    if item["name"].casefold()
                    == requested_item.item_name.strip().casefold()
                ),
                None,
            )

            if matching_item is None:
                return {
                    "success": False,
                    "execution_status": "not_executed",
                    "message": (
                        f"{requested_item.item_name} "
                        "is not available on the menu."
                    ),
                }

            item_id = matching_item["item_id"]
            seen_items[item_id] = (
                seen_items.get(item_id, 0)
                + requested_item.quantity
            )

        for item_id, quantity in seen_items.items():
            matching_item = next(
                item for item in menu
                if item["item_id"] == item_id
            )

            if matching_item["stock"] < quantity:
                return {
                    "success": False,
                    "execution_status": "not_executed",
                    "message": (
                        f"Insufficient stock for {matching_item['name']}. "
                        f"Available stock: {matching_item['stock']}."
                    ),
                }

            requested_items.append({
                "item_id": item_id,
                "quantity": quantity,
            })

        try:
            order = execute_order(
                guest_id=context.guest_id,
                room=context.room,
                items=requested_items,
                placed_at=now.isoformat(timespec="seconds"),
            )
        except (OSError, ValueError) as error:
            return {
                "success": False,
                "execution_status": "failed",
                "message": f"Could not place the order: {error}",
            }

        return {
            "success": True,
            "execution_status": "executed",
            "order": order,
            "message": (
                f"Order {order['order_id']} confirmed for room "
                f"{context.room}. Total: ₹{order['total_amount']}."
            ),
        }


    return mcp



def load_context_from_environment() -> GuestContext:
    guest_id = os.environ.get("HOSTEL_GUEST_ID")
    room = os.environ.get("HOSTEL_GUEST_ROOM")

    if not guest_id or not room:
        raise RuntimeError(
            "HOSTEL_GUEST_ID and HOSTEL_GUEST_ROOM "
            "must be provided."
        )

    context = create_guest_context(guest_id)

    if context.room != room:
        raise RuntimeError(
            "Guest room does not match authenticated guest."
        )

    return context


# MCP Inspector and MCP clients discover this instance.
mcp = create_mcp_server(load_context_from_environment())


if __name__ == "__main__":
    mcp.run(transport="stdio")
