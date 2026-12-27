
from typing import Annotated, Any, TypedDict

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages


class InvestigationState(TypedDict):

    investigation_id: str

    query: str

    started_at: str

    completed_at: str

    messages: Annotated[
        list[BaseMessage],
        add_messages,
    ]

    model_rounds: int

    tool_calls: int

    evidence: list[dict[str, Any]]

    status: str

    termination_reason: str

    final_report: str
