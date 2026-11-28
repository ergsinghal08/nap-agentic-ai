import pytest
from agents import SQLiteSession


@pytest.mark.asyncio
async def test_session_remembers_previous_messages(tmp_path):
    db_path = tmp_path / "test_conversations.sqlite3"

    # First application interaction
    session = SQLiteSession(
        session_id="test-guest-305",
        db_path=str(db_path),
    )

    await session.add_items([
        {"role": "user", "content": "Show me the menu."},
        {"role": "assistant", "content": "Here is our menu."},
    ])

    session.close()

    # Reopen the same session to verify stored history.
    resumed_session = SQLiteSession(
        session_id="test-guest-305",
        db_path=str(db_path),
    )

    try:
        history = await resumed_session.get_items()

        assert len(history) == 2
        assert history[0]["content"] == "Show me the menu."
        assert history[1]["content"] == "Here is our menu."

    finally:
        resumed_session.close()