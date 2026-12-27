
from langchain_google_genai import ChatGoogleGenerativeAI

from app.config import settings


def create_llm() -> ChatGoogleGenerativeAI:

    return ChatGoogleGenerativeAI(
        model=settings.gemini_model,
        google_api_key=(
            settings.google_api_key.get_secret_value()
        ),
        timeout=60,
        max_retries=2,
    )


def create_investigation_llm():

    from app.tools.registry import INVESTIGATION_TOOLS

    llm = create_llm()

    return llm.bind_tools(
        INVESTIGATION_TOOLS
    )
