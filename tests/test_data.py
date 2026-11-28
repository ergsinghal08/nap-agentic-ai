
from dataclasses import FrozenInstanceError

import pytest

from hostel_concierge.core.context import (
    create_demo_guest_context,
    create_guest_context,
)
from hostel_concierge.core.data_store import (
    get_all_guests,
    get_all_menu_items,
    get_guest_by_id,
    get_kitchen_hours,
    get_menu_item,
)


def test_guest_data_exists():
    guests = get_all_guests()

    assert len(guests) == 5


def test_checked_out_guest_exists():
    guest = get_guest_by_id("G003")

    assert guest is not None
    assert guest["status"] == "checked-out"


def test_future_booking_exists():
    guest = get_guest_by_id("G004")

    assert guest is not None
    assert guest["status"] == "booked"


def test_logged_in_guest_context():
    context = create_demo_guest_context()

    assert context.guest_id == "G001"
    assert context.room == "305"


def test_unknown_guest_context_rejected():
    with pytest.raises(ValueError):
        create_guest_context("G999")


def test_guest_context_is_immutable():
    context = create_demo_guest_context()

    with pytest.raises(FrozenInstanceError):
        context.room = "204"


def test_menu_contains_eight_items():
    menu = get_all_menu_items()

    assert len(menu) == 8


def test_out_of_stock_item_exists():
    item = get_menu_item("M004")

    assert item is not None
    assert item["stock"] == 0


def test_peanut_item_exists():
    item = get_menu_item("M005")

    assert item is not None
    assert "peanuts" in item["allergens"]


def test_kitchen_hours_exist():
    data = get_kitchen_hours()

    assert data["timezone"] == "Asia/Kolkata"
    assert len(data["meals"]) == 3
