import asyncio
import uuid
from pathlib import Path

from dotenv import load_dotenv
from agents import SQLiteSession, set_tracing_disabled

from hostel_concierge.core.context import create_demo_guest_context
from hostel_concierge.agents.orchestrator import run_concierge_once


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"
SESSION_DB = DATA_DIR / "conversations.sqlite3"


async def main():
    load_dotenv()
    set_tracing_disabled(True)

    guest_context = create_demo_guest_context()

    # Create a new conversation ID for this application session.
    session_id = (
        f"hostel-{guest_context.guest_id}-{uuid.uuid4().hex}"
    )

    # All messages in this CLI session share this memory.
    session = SQLiteSession(
        session_id=session_id,
        db_path=str(SESSION_DB),
    )

    print("Sunrise Hostel Concierge")
    print(f"Guest room: {guest_context.room}")
    print("Type 'exit' to end the conversation.")
    print()

    try:
        while True:
            message = input("You: ").strip()

            if message.lower() in {"exit", "quit"}:
                print("Concierge: Thank you for staying with us!")
                break

            if not message:
                continue

            try:
                response = await run_concierge_once(
                    message=message,
                    guest_context=guest_context,
                    session=session,
                )
                print(f"\nConcierge: {response}\n")

            except Exception as error:
                print(f"\nError: {error}\n")

    finally:
        session.close()


if __name__ == "__main__":
    asyncio.run(main())