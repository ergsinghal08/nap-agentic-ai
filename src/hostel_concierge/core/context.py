
from dataclasses import dataclass

from hostel_concierge.core.data_store import get_guest_by_id
from hostel_concierge.core.limits import RequestUsage


@dataclass(frozen=True)
class GuestContext:
    guest_id: str
    room: str


@dataclass
class ConciergeRequestContext:
    guest: GuestContext
    usage: RequestUsage


def create_guest_context(authenticated_guest_id: str) -> GuestContext:
    guest = get_guest_by_id(authenticated_guest_id)

    if guest is None:
        raise ValueError("Authenticated guest not found")

    return GuestContext(
        guest_id=guest["guest_id"],
        room=guest["room"],
    )


def create_demo_guest_context() -> GuestContext:
    return create_guest_context("G001")
