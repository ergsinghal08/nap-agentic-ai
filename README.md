# Sunrise Hostel Concierge

A command-line hostel concierge built with OpenAI Agents SDK and MCP. An
orchestrator delegates guest requests to booking and kitchen specialists,
which use tools exposed by a local MCP server.

## What it does

- Retrieves the authenticated guest's booking and room.
- Answers questions about kitchen hours and the menu.
- Handles check-in/check-out requests and food orders, with approval before
  those actions execute.
- Keeps conversation history in a SQLite session while the CLI is running.
- Limits model calls to 5 per agent and calls to each tool to 3 per request.

### Agent and tool access

The orchestrator calls the Booking and Kitchen Specialists as tools. Each
specialist connects to the MCP server with an allow-list containing only its
own tools:

| Specialist | Tool | Approval |
| --- | --- | --- |
| Booking | `get_my_booking` | No |
| Booking | `request_booking_action` | Yes |
| Kitchen | `get_menu_and_status` | No |
| Kitchen | `place_order` | Yes |

Approval is requested in the CLI. Read-only lookups do not require approval.

### Guest identity and room

The application creates a trusted `GuestContext` and passes it to the
orchestrator and MCP clients. Guest ID and room are not tool arguments, so a
guest cannot change the identity used for a lookup by typing another ID or
room. The MCP server validates that its configured room belongs to the
configured guest.

The demo CLI currently uses guest `G001` from `data/guests.json`. For an
application with authentication, replace `create_demo_guest_context()` in
`src/hostel_concierge/main.py` with `create_guest_context()` using the
authenticated guest ID.

## Requirements

- Python 3.12 or newer
- [uv](https://docs.astral.sh/uv/)
- A Groq API key for the configured model

## Setup

```bash
uv sync --all-groups
cp .env.example .env
```

Edit `.env` and set `GROQ_API_KEY` to your own key. Do not commit `.env` or
share the key. `GROQ_MODEL` defaults to `openai/gpt-oss-20b`.

## Run the CLI

```bash
uv run python -m hostel_concierge.main
```

Type `exit` or `quit` to end the conversation. The CLI creates a new SQLite
session each time it starts; messages in that running session share history.
Session data is stored in `data/conversations.sqlite3`.

The CLI currently selects the demo guest directly. The `HOSTEL_GUEST_ID` and
`HOSTEL_GUEST_ROOM` values in `.env` are used when starting the MCP server
directly, not to select the CLI guest.

## Run the MCP server directly

The application normally launches the stdio MCP server automatically for
each request. To run it directly, provide a matching guest ID and room:

```bash
HOSTEL_GUEST_ID=G001 HOSTEL_GUEST_ROOM=305 \
  uv run python -m hostel_concierge.mcp_servers.hostel_server
```

The server communicates over stdio; its stdout is reserved for MCP
JSON-RPC messages.

## Data and current behavior

Demo bookings, menu items, kitchen hours, and orders are stored in JSON files
under `data/`. The configured breakfast service runs from 07:00 to 11:00
in the `Asia/Kolkata` timezone.

Food orders are immediate, not scheduled for a future time. The kitchen must
be open to place an order, and the guest must approve the order before it is
executed. The current order tool does not guarantee preparation for a
specific pickup time.

## Tests

```bash
uv run pytest -q
```
## Repository
You can find the source code, latest updates, and issue tracker on [GitHub](https://github.com/ergsinghal08/nap-agentic-ai/tree/main).
