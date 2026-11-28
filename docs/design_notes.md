# Sunrise Hostel Concierge – Design Note

## Why an orchestrator with two specialists and not one agent?

I created an Orchestrator and two speciality agents to segregate functionality. The Orchestrator communicates with the guest and assigns work to the appropriate speciality agent. Results are then merged by the Orchestrator and returned to the guest.

The Booking Speciality agent is responsible for managing bookings; including rooms and check in/out.
The Kitchen Speciality agent manages kitchen opening times, menu items, stock and food ordering.

Speciality agents are accessed by the Orchestrator via `booking_agent.as_tool()` and `kitchen_agent.as_tool()` in `agents/orchestrator.py`.

Although a single agent could manage both processes, it would unnecessarily have access to both sets of tools. Segregation enables more straightforward management of tool access and ensures a clear focus. It also facilitates further development and testing.

## How do you enforce approval and tool access in code?
In addition to prompts, I have utilised code to enforce security and approval.

Access to tools is defined in code within `core/mcp_clients.py` using an allow list. The Booking Speciality agent is allocated just booking tools and the Kitchen Speciality agent is allocated just kitchen tools.

Approvals are formatted in `core/config.py` with `APPROVAL_REQUIRED_TOOLS`.
Guests can freely view information. However, booking and ordering require a guest to approve or disapprove. If a guest does so, the application continues running the same agent from where it was paused.

An authorised guest’s ID and room are provided to the application which then adds them to a `GuestContext`. This is subsequently relayed to the Orchestrator, and then shared with speciality agents and MCP tools. Values within this context are not analysed or modified by the model.

Whilst prompts influence agents’ behaviour, they alone cannot enforce approval and tool access. As an LLM may misinterpret prompts it is essential to also utilise code-based enforcement.

## How did you test each hard case?

I  produced dummy data for guests and menus to allow me to test both typical and challenging situations.

Booking information – confirmed that an authorised guest can successfully view their booking and room information.

Booking approval – approved and disapproved booking functionality.

Kitchen ordering – tested situations where the model failed to identify an order’s quantity. Stock was also analysed and then approved and ordered.

Kitchen constraints – simulated a shut kitchen and low stock levels.

Unauthorised access – attempted to access another guest’s room information to confirm that the authorised guest context cannot be altered.

Topic outside of remit – asked about the weather to confirm that the Concierge correctly refuses to address topics outside its scope.

Maximums – tested maximums for model and tool function calls to avoid overuse.

Tool access – confirmed that speciality agents only had access to their relevant set of MCP tools.

Reference prompts are stored within the `traces/` folder. These illustrate and record tested situations along with outcomes.

As a whole, the design emphasises ease-of-use for guests. Enforcement of access, approvals and function is undertaken via application code.
