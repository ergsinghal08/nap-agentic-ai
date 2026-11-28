
import os

from agents import OpenAIChatCompletionsModel
from openai import AsyncOpenAI


GROQ_BASE_URL = "https://api.groq.com/openai/v1"


def create_llm_model() -> OpenAIChatCompletionsModel:
    api_key = os.getenv("GROQ_API_KEY")

    if not api_key:
        raise RuntimeError(
            "GROQ_API_KEY is missing. Check your .env file."
        )

    model_name = os.getenv(
        "GROQ_MODEL",
        "openai/gpt-oss-20b",
    )

    client = AsyncOpenAI(
        api_key=api_key,
        base_url=GROQ_BASE_URL,
    )

    return OpenAIChatCompletionsModel(
        model=model_name,
        openai_client=client,
    )
