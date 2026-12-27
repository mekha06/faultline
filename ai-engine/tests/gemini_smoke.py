from langchain_core.messages import HumanMessage, SystemMessage

from app.agents.llm import create_llm


def main():
    llm = create_llm()

    messages = [
        SystemMessage(
            content=(
                "You are NetSentinel, an AI-powered "
                "Site Reliability Engineering assistant. "
                "Be concise, accurate and evidence-driven."
            )
        ),
        HumanMessage(
            content=(
                "Introduce yourself in two sentences "
                "and explain your role in investigating "
                "microservice failures."
            )
        ),
    ]

    print("Connecting to Gemini...\n")

    response = llm.invoke(messages)

    print("Gemini connection successful!\n")
    print("Response:")
    print(response.text)


if __name__ == "__main__":
    main()