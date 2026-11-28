
from types import SimpleNamespace

import pytest

from hostel_concierge.core.limits import (
    RequestLimitExceeded,
    RequestLimitHooks,
    RequestLimits,
    RequestUsage,
)


def test_model_calls_are_counted_per_agent():
    usage = RequestUsage(
        limits=RequestLimits(max_model_calls_per_agent=2)
    )

    usage.record_model_call("Orchestrator")
    usage.record_model_call("Orchestrator")
    usage.record_model_call("Booking Specialist")

    assert usage.model_calls == {
        "Orchestrator": 2,
        "Booking Specialist": 1,
    }


def test_model_call_limit_is_enforced():
    usage = RequestUsage(
        limits=RequestLimits(max_model_calls_per_agent=2)
    )

    usage.record_model_call("Orchestrator")
    usage.record_model_call("Orchestrator")

    with pytest.raises(RequestLimitExceeded):
        usage.record_model_call("Orchestrator")


def test_tool_calls_are_counted_per_tool():
    usage = RequestUsage(
        limits=RequestLimits(max_calls_per_tool=2)
    )

    usage.record_tool_call("get_my_booking")
    usage.record_tool_call("get_my_booking")
    usage.record_tool_call("get_menu_and_status")

    assert usage.tool_calls == {
        "get_my_booking": 2,
        "get_menu_and_status": 1,
    }


def test_tool_call_limit_is_enforced():
    usage = RequestUsage(
        limits=RequestLimits(max_calls_per_tool=2)
    )

    usage.record_tool_call("place_order")
    usage.record_tool_call("place_order")

    with pytest.raises(RequestLimitExceeded):
        usage.record_tool_call("place_order")

@pytest.mark.asyncio
async def test_hooks_enforce_model_and_tool_limits():
    usage = RequestUsage(
        limits=RequestLimits(
            max_model_calls_per_agent=1,
            max_calls_per_tool=1,
        )
    )
    context = SimpleNamespace(context=SimpleNamespace(usage=usage))
    hooks = RequestLimitHooks("Booking Specialist", count_tools=True)

    await hooks.on_llm_start(context, None, None, [])
    with pytest.raises(RequestLimitExceeded, match="model-call limit"):
        await hooks.on_llm_start(context, None, None, [])

    tool = SimpleNamespace(name="booking_specialist")
    await hooks.on_tool_start(context, None, tool)
    with pytest.raises(RequestLimitExceeded, match="tool-call limit"):
        await hooks.on_tool_start(context, None, tool)

    assert usage.tool_calls == {"booking_specialist": 1}
