
import asyncio
from dotenv import load_dotenv

from agents import Agent, Runner, set_tracing_disabled

from hostel_concierge.core.llm import create_llm_model


async def main():
    load_dotenv()
    set_tracing_disabled(True)

    agent = Agent(
        name="Groq Agent Test",
        instructions="You are a helpful assistant.",
        model=create_llm_model(),
    )

    result = await Runner.run(
        agent,
        "Reply exactly: Groq Agents SDK integration successful."
    )

    print(result.final_output)


if __name__ == "__main__":
    asyncio.run(main())
