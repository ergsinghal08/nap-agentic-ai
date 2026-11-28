from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import pytest

from hostel_concierge.agents.orchestrator import (
    create_orchestrator_agent,
    run_concierge_once,
)
from hostel_concierge.core.context import GuestContext


def create_mock_agent():
    class MockAgent:
        def as_tool(self, **kwargs):
            return SimpleNamespace(
                name=kwargs["tool_name"],
                description=kwargs["tool_description"],
            )

    return MockAgent()


def test_orchestrator_has_only_specialist_tools():
    with patch(
        "hostel_concierge.agents.orchestrator.create_llm_model",
        return_value=None,
    ):
        booking_agent = create_mock_agent()
        kitchen_agent = create_mock_agent()

        orchestrator = create_orchestrator_agent(
            booking_agent,
            kitchen_agent,
        )

        assert orchestrator.name == "Hostel Concierge Orchestrator"

        tool_names = {
            tool.name for tool in orchestrator.tools
        }

        assert tool_names == {
            "booking_specialist",
            "kitchen_specialist",
        }

        assert orchestrator.hooks.count_tools
        assert not orchestrator.mcp_servers


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("decision", "expected_action"),
    [("yes", "approve"), ("no", "reject")],
)
async def test_specialist_approval_interrupt_resumes_conversation(
    decision,
    expected_action,
):
    class StubMCPClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc_value, traceback):
            return False

    interruption = SimpleNamespace(
        name="place_order",
        arguments='{"items": []}',
    )
    state = Mock()
    interrupted_result = Mock(
        interruptions=[interruption],
        to_state=Mock(return_value=state),
    )
    completed_result = Mock(
        interruptions=[],
        final_output="Request handled.",
    )
    session = object()

    with (
        patch(
            "hostel_concierge.agents.orchestrator.create_booking_mcp_client",
            return_value=StubMCPClient(),
        ),
        patch(
            "hostel_concierge.agents.orchestrator.create_kitchen_mcp_client",
            return_value=StubMCPClient(),
        ),
        patch(
            "hostel_concierge.agents.orchestrator.create_booking_agent",
            return_value=object(),
        ),
        patch(
            "hostel_concierge.agents.orchestrator.create_kitchen_agent",
            return_value=object(),
        ),
        patch(
            "hostel_concierge.agents.orchestrator.create_orchestrator_agent",
            return_value=object(),
        ),
        patch(
            "hostel_concierge.agents.orchestrator.Runner.run",
            new_callable=AsyncMock,
            side_effect=[interrupted_result, completed_result],
        ) as runner_run,
        patch("builtins.input", return_value=decision),
    ):
        response = await run_concierge_once(
            message="Order food",
            guest_context=GuestContext(guest_id="G001", room="305"),
            session=session,
        )

    assert response == "Request handled."
    assert runner_run.await_count == 2
    assert runner_run.await_args_list[1].args[1] is state
    assert runner_run.await_args_list[1].kwargs["session"] is session
    assert runner_run.await_args_list[0].kwargs["context"] is (
        runner_run.await_args_list[1].kwargs["context"]
    )

    if expected_action == "approve":
        state.approve.assert_called_once_with(
            interruption,
            always_approve=False,
        )
        state.reject.assert_not_called()
    else:
        state.reject.assert_called_once_with(interruption)
        state.approve.assert_not_called()