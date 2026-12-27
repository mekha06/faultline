
import json

from datetime import datetime, timezone
from uuid import uuid4

from langchain_core.messages import (
    SystemMessage,
    HumanMessage,
    ToolMessage,
)

from langgraph.graph import (
    StateGraph,
    START,
    END,
)

from app.agents.llm import (
    create_llm,
    create_investigation_llm,
)

from app.agents.prompts import (
    INVESTIGATION_SYSTEM_PROMPT,
)

from app.schemas.investigation import (
    InvestigationState,
)

from app.tools.registry import TOOL_MAP


MAX_MODEL_ROUNDS = 6
MAX_TOOL_CALLS = 12


def utc_now() -> str:

    return datetime.now(
        timezone.utc
    ).isoformat()


async def initialize_node(
    state: InvestigationState,
) -> dict:

    return {
        "status": "investigating",
        "started_at": utc_now(),
        "messages": [
            SystemMessage(
                content=INVESTIGATION_SYSTEM_PROMPT
            ),
            HumanMessage(
                content=state["query"]
            ),
        ],
    }


async def reasoning_node(
    state: InvestigationState,
) -> dict:

    llm = create_investigation_llm()

    response = await llm.ainvoke(
        state["messages"]
    )

    return {
        "messages": [response],
        "model_rounds": (
            state["model_rounds"] + 1
        ),
    }


async def execute_tools_node(
    state: InvestigationState,
) -> dict:

    last_message = state["messages"][-1]

    tool_messages = []

    evidence = list(state["evidence"])

    total_calls = state["tool_calls"]

    for call in last_message.tool_calls:

        tool_name = call["name"]

        arguments = call["args"]

        executed = False

        if total_calls >= MAX_TOOL_CALLS:

            result = json.dumps({
                "success": False,
                "error": "tool_budget_exceeded",
            })

        else:

            total_calls += 1

            selected_tool = TOOL_MAP.get(
                tool_name
            )

            if selected_tool is None:

                result = json.dumps({
                    "success": False,
                    "error": "unknown_tool",
                })

            else:

                try:

                    executed = True

                    result = await selected_tool.ainvoke(
                        arguments
                    )

                except Exception:

                    result = json.dumps({
                        "success": False,
                        "error": "tool_execution_failed",
                    })

        try:

            parsed_result = json.loads(result)

        except (TypeError, json.JSONDecodeError):

            parsed_result = {
                "success": False,
                "error": "invalid_tool_response",
            }

        evidence_id = (
            f"E{len(evidence) + 1:03d}"
        )

        evidence_entry = {
            "evidence_id": evidence_id,
            "timestamp": utc_now(),
            "tool": tool_name,
            "arguments": arguments,
            "executed": executed,
            "success": (
                executed
                and isinstance(parsed_result, dict)
                and parsed_result.get("success") is not False
                and bool(parsed_result.get("source"))
            ),
            "result": parsed_result,
        }

        evidence.append(evidence_entry)

        tool_messages.append(
            ToolMessage(
                content=json.dumps(
                    evidence_entry,
                    ensure_ascii=False,
                    default=str,
                ),
                tool_call_id=call["id"],
                name=tool_name,
            )
        )

    return {
        "messages": tool_messages,
        "evidence": evidence,
        "tool_calls": total_calls,
    }


def route_after_reasoning(
    state: InvestigationState,
) -> str:

    last_message = state["messages"][-1]

    if last_message.tool_calls:

        return "execute_tools"

    return "finalize"


def route_after_tools(
    state: InvestigationState,
) -> str:

    if (
        state["model_rounds"]
        >= MAX_MODEL_ROUNDS
    ):

        return "finalize"

    if (
        state["tool_calls"]
        >= MAX_TOOL_CALLS
    ):

        return "finalize"

    return "reasoning"


async def finalize_node(
    state: InvestigationState,
) -> dict:

    successful_evidence = [
        entry
        for entry in state["evidence"]
        if entry["success"]
    ]

    if not successful_evidence:

        return {
            "status": "insufficient_evidence",
            "termination_reason": (
                "No successful evidence collection"
            ),
            "completed_at": utc_now(),
            "final_report": (
                "The investigation could not collect "
                "sufficient evidence to establish "
                "a probable root cause."
            ),
        }

    budget_reached = (
        state["model_rounds"] >= MAX_MODEL_ROUNDS
        or state["tool_calls"] >= MAX_TOOL_CALLS
    )

    termination_reason = (
        "Investigation budget reached"
        if budget_reached
        else "Model completed investigation"
    )

    llm = create_llm()

    final_messages = [
        *state["messages"],

        HumanMessage(
            content=(
                "Finalize the investigation now using "
                "only the evidence already collected. "
                "Follow the final report format in the "
                "system instructions. Reference evidence "
                "IDs for factual claims. Do not call "
                "additional tools. Explicitly disclose "
                "any missing evidence or uncertainty. "
                f"Termination reason: {termination_reason}."
            )
        ),
    ]

    response = await llm.ainvoke(
        final_messages
    )

    return {
        "messages": [response],
        "status": (
            "budget_exhausted"
            if budget_reached
            else "completed"
        ),
        "termination_reason": termination_reason,
        "completed_at": utc_now(),
        "final_report": response.text,
    }


def build_investigation_graph():

    graph = StateGraph(
        InvestigationState
    )

    graph.add_node(
        "initialize",
        initialize_node,
    )

    graph.add_node(
        "reasoning",
        reasoning_node,
    )

    graph.add_node(
        "execute_tools",
        execute_tools_node,
    )

    graph.add_node(
        "finalize",
        finalize_node,
    )

    graph.add_edge(
        START,
        "initialize",
    )

    graph.add_edge(
        "initialize",
        "reasoning",
    )

    graph.add_conditional_edges(
        "reasoning",
        route_after_reasoning,
        {
            "execute_tools": "execute_tools",
            "finalize": "finalize",
        },
    )

    graph.add_conditional_edges(
        "execute_tools",
        route_after_tools,
        {
            "reasoning": "reasoning",
            "finalize": "finalize",
        },
    )

    graph.add_edge(
        "finalize",
        END,
    )

    return graph.compile()


investigation_graph = (
    build_investigation_graph()
)


async def investigate(
    query: str,
) -> InvestigationState:

    query = query.strip()

    if not query:

        raise ValueError(
            "Investigation query cannot be empty"
        )

    if len(query) > 4000:

        raise ValueError(
            "Investigation query is too long"
        )

    initial_state: InvestigationState = {
        "investigation_id": str(uuid4()),
        "query": query,
        "started_at": "",
        "completed_at": "",
        "messages": [],
        "model_rounds": 0,
        "tool_calls": 0,
        "evidence": [],
        "status": "pending",
        "termination_reason": "",
        "final_report": "",
    }

    return await investigation_graph.ainvoke(
        initial_state,
        config={
            "recursion_limit": 30,
        },
    )
