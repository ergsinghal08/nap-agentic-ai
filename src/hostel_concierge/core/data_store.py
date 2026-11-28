
import json
from pathlib import Path
from typing import Any


# Project root directory
PROJECT_ROOT = Path(__file__).resolve().parents[3]

DATA_DIR = PROJECT_ROOT / "data"


def load_json(filename: str) -> dict[str, Any]:
    """
    Load a JSON file from the data directory.
    """
    file_path = DATA_DIR / filename

    if not file_path.exists():
        raise FileNotFoundError(
            f"Data file not found: {file_path}"
        )

    with file_path.open("r", encoding="utf-8") as file:
        return json.load(file)


def get_all_guests() -> list[dict[str, Any]]:
    """
    Return all hostel guests.
    """
    data = load_json("guests.json")
    return data["guests"]


def get_guest_by_id(
    guest_id: str,
) -> dict[str, Any] | None:
    """
    Find a guest using their guest ID.
    """
    return next(
        (
            guest
            for guest in get_all_guests()
            if guest["guest_id"] == guest_id
        ),
        None,
    )


def get_all_menu_items() -> list[dict[str, Any]]:
    """
    Return all kitchen menu items.
    """
    data = load_json("menu.json")
    return data["menu"]


def get_menu_item(
    item_id: str,
) -> dict[str, Any] | None:
    """
    Find a menu item using its ID.
    """
    return next(
        (
            item
            for item in get_all_menu_items()
            if item["item_id"] == item_id
        ),
        None,
    )


def get_kitchen_hours() -> dict[str, Any]:
    """
    Return kitchen operating hours.
    """
    return load_json("kitchen_hours.json")

def update_guest_status(
    guest_id: str,
    new_status: str,
) -> dict[str, Any] | None:
    """Update the status of an existing guest booking."""

    allowed_statuses = {"checked-in", "checked-out"}

    if new_status not in allowed_statuses:
        raise ValueError(f"Unsupported booking status: {new_status}")

    file_path = DATA_DIR / "guests.json"

    data = load_json("guests.json")

    guest = next(
        (
            item
            for item in data["guests"]
            if item["guest_id"] == guest_id
        ),
        None,
    )

    if guest is None:
        return None

    guest["status"] = new_status

    temp_path = file_path.with_suffix(".tmp")

    with temp_path.open("w", encoding="utf-8") as file:
        json.dump(data, file, indent=2, ensure_ascii=False)

    temp_path.replace(file_path)

    return guest


import uuid


def _write_json_atomically(file_path: Path, data: dict[str, Any]) -> None:
    """Write JSON through a temporary file before replacing the original."""
    temp_path = file_path.with_suffix(file_path.suffix + ".tmp")

    with temp_path.open("w", encoding="utf-8") as file:
        json.dump(data, file, indent=2, ensure_ascii=False)

    temp_path.replace(file_path)


def execute_order(
    guest_id: str,
    room: str,
    items: list[dict[str, Any]],
    placed_at: str,
) -> dict[str, Any]:
    """
    Persist an approved order and deduct its stock.

    Items must contain item_id and quantity. Stock is checked again
    here so an order cannot use stale availability information.
    """
    menu_path = DATA_DIR / "menu.json"
    orders_path = DATA_DIR / "orders.json"

    with menu_path.open("r", encoding="utf-8") as file:
        menu_data = json.load(file)

    if orders_path.exists():
        with orders_path.open("r", encoding="utf-8") as file:
            orders_data = json.load(file)
    else:
        orders_data = {"orders": []}

    menu_by_id = {
        item["item_id"]: item
        for item in menu_data["menu"]
    }

    # Combine duplicate item IDs before checking stock.
    quantities: dict[str, int] = {}

    for requested in items:
        item_id = requested["item_id"]
        quantity = requested["quantity"]

        if not isinstance(quantity, int) or quantity <= 0:
            raise ValueError("Order quantity must be a positive integer.")

        quantities[item_id] = quantities.get(item_id, 0) + quantity

    order_items = []
    total_amount = 0

    for item_id, quantity in quantities.items():
        menu_item = menu_by_id.get(item_id)

        if menu_item is None:
            raise ValueError(f"Menu item {item_id} was not found.")

        if menu_item["stock"] < quantity:
            raise ValueError(
                f"Insufficient stock for {menu_item['name']}. "
                f"Available stock: {menu_item['stock']}."
            )

        subtotal = menu_item["price"] * quantity
        total_amount += subtotal

        order_items.append({
            "item_id": item_id,
            "item_name": menu_item["name"],
            "quantity": quantity,
            "unit_price": menu_item["price"],
            "subtotal": subtotal,
            "allergens": menu_item["allergens"],
        })

    # Deduct stock only after every item has passed validation.
    for item in order_items:
        menu_by_id[item["item_id"]]["stock"] -= item["quantity"]

    order = {
        "order_id": f"ORD-{uuid.uuid4().hex[:8].upper()}",
        "guest_id": guest_id,
        "room": room,
        "items": order_items,
        "total_amount": total_amount,
        "currency": "INR",
        "placed_at": placed_at,
        "status": "confirmed",
    }

    orders_data["orders"].append(order)

    _write_json_atomically(menu_path, menu_data)
    _write_json_atomically(orders_path, orders_data)

    return order

