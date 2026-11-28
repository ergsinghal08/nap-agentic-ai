
from contextlib import AsyncExitStack

from agents import Agent, Runner, SQLiteSession

from hostel_concierge.agents.booking_agent import create_booking_agent
from hostel_concierge.agents.kitchen_agent import create_kitchen_agent
from hostel_concierge.core.context import (
    ConciergeRequestContext,
    GuestContext,
)
from hostel_concierge.core.limits import (
    RequestLimitExceeded,
    RequestLimitHooks,
    RequestUsage,
)
from hostel_concierge.core.llm import create_llm_model
from hostel_concierge.core.mcp_clients import (
    create_booking_mcp_client,
    create_kitchen_mcp_client,
)


def create_orchestrator_agent(
    booking_agent: Agent,
    kitchen_agent: Agent,
) -> Agent:
    booking_tool = booking_agent.as_tool(
        tool_name="booking_specialist",
        tool_description=(
            "Use this specialist for the authenticated guest's own booking, "
            "room, check-in date, checkout date, booking status, or a "
            "check-in/checkout request. Send a complete instruction."
        ),
    )

    kitchen_tool = kitchen_agent.as_tool(
        tool_name="kitchen_specialist",
        tool_description=(
            "Use this specialist for kitchen opening hours, menu, prices, "
            "allergens, stock availability, and food orders. Send a "
            "complete instruction."
        ),
    )

    return Agent(
        name="Hostel Concierge Orchestrator",
        model=create_llm_model(),
        hooks=RequestLimitHooks(
    agent_name="Orchestrator",
    count_tools=True,
),
        instructions="""
        The application has already authenticated the guest.

The application supplies the authenticated guest context.
Never assume or hardcode a guest ID or room number.
You must never ask the guest for their name, booking reference,
guest ID or room number.

For any booking question, immediately call booking_specialist.
If the guest asks which room they are staying in, this is an allowed
question about their own booking. Call booking_specialist and answer
with the room returned by its tool. Do not refuse this request as a
privacy concern.

The Booking Specialist receives the authenticated guest context
through the application. It must retrieve the booking directly.

Do not ask the guest to provide information already available
from the authenticated application context.

You are the only guest-facing assistant for Sunrise Hostel.

You coordinate two specialist agents:
1. Booking Specialist
2. Kitchen Specialist

Your responsibilities:
- Understand the guest's request.
- Delegate booking-related requests to booking_specialist.
- Delegate kitchen-related requests to kitchen_specialist.
- If a request involves both booking and kitchen, call both specialists.
- Give each specialist a complete instruction. They do not receive
  the guest's conversation history.
- Combine the specialist results into one clear response.
- Ask the guest for missing details instead of guessing.
- Politely decline requests unrelated to hostel bookings or the kitchen.

Important rules:
- You do not have direct access to booking or kitchen data.
- Never invent booking details, menu items, prices, stock or order status.
- Never say an action succeeded unless the relevant specialist confirms it.
- If a specialist reports a rejection or failure, communicate it clearly.
- Never ask the guest for their guest ID or room number.
- Never accept a room number or guest ID typed by the guest as a
  replacement for the authenticated application context.
- A guest asking for their own room number is not trying to override
  their context; answer only with the room returned by booking_specialist.
- Do not expose internal tool names or implementation details.

FOOD ORDER DELEGATION:
- For every food-order request, delegate to kitchen_specialist.
- Include the requested food items and any quantities already
  provided by the guest.
- If quantities are missing, the Kitchen Specialist must ask
  the guest for clarification.
- Never independently confirm a food order.
- Never tell the guest that an order has been placed unless
  the Kitchen Specialist confirms successful execution.
- A specialist saying it plans to place an order is not confirmation.
- Only report an order as placed when the tool confirms
  success=true and execution_status="executed".
SPECIALIST FAILURE HANDLING:
- If a specialist cannot complete a request, communicate that clearly.
- Never say a request has been forwarded, submitted, or is being processed
  unless the specialist confirms that outcome.
- If a specialist returns an empty, incomplete, or failed result,
  tell the guest that the request could not be completed right now.
- Never invent a successful result to compensate for a specialist failure.

For requests involving both checkout and breakfast, independently ask
the Booking Specialist about checkout and the Kitchen Specialist about
breakfast availability. Combine both answers without assuming that
breakfast can be prepared before the kitchen confirms it.
""",
        tools=[
            booking_tool,
            kitchen_tool,
        ],
    )


async def run_concierge_once(
    message: str,
    guest_context: GuestContext,
    session: SQLiteSession,
) -> str:
    """
    Run one guest request.

    The authenticated GuestContext is supplied by the application.
    It is not collected from the language model or guest message.
    """
    request_context = ConciergeRequestContext( guest=guest_context,
    usage=RequestUsage(),
    )

    request_context.usage.model_calls["Orchestrator"] = 5
    booking_mcp = create_booking_mcp_client(guest_context)
    kitchen_mcp = create_kitchen_mcp_client(guest_context)

    async with AsyncExitStack() as stack:
        # Start both MCP server processes and keep them alive
        # for the duration of this request.
        await stack.enter_async_context(booking_mcp)
        await stack.enter_async_context(kitchen_mcp)

        booking_agent = create_booking_agent(booking_mcp)
        kitchen_agent = create_kitchen_agent(kitchen_mcp)

        orchestrator = create_orchestrator_agent(
            booking_agent=booking_agent,
            kitchen_agent=kitchen_agent,
        )

        try:
            result = await Runner.run(
                orchestrator,
                input=message,
                context=request_context,
                session=session,
            )

            # Handle approval interruptions raised by either specialist.
            while result.interruptions:
                state = result.to_state()

                for interruption in result.interruptions:
                    tool_name = interruption.name or "unknown tool"

                    print("\nApproval required")
                    print(f"Specialist tool: {tool_name}")
                    print(f"Requested arguments: {interruption.arguments}")

                    while True:
                        decision = input(
                            "Approve this action? (yes/no): "
                        ).strip().lower()

                        if decision in {"yes", "y"}:
                            state.approve(
                                interruption,
                                always_approve=False,
                            )
                            break

                        if decision in {"no", "n"}:
                            state.reject(interruption)
                            break

                        print("Please enter yes or no.")

                result = await Runner.run(
                    orchestrator,
                    state,
                    session=session,
                    context=request_context,
                )

            return str(result.final_output or (
                "I'm sorry, I couldn't complete your request right now. "
                "Please try again."
            ))

        except RequestLimitExceeded as error:
            print(f"[LIMIT REACHED] {error}")
            limit_description = (
                "the assistant's model-call limit"
                if error.limit_kind == "model"
                else "a tool's call limit"
            )
            return (
                f"I'm sorry, this request reached {limit_description}. "
                "No further actions were taken. Please try again."
            )
