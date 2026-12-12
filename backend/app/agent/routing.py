"""Pure decisions shared by intake and reassessment."""

from langgraph.graph import END

from app.agent.state import AgentState
from app.schemas.common import RunStatus


def route(state: AgentState, *, limit: int) -> str:
    if state["status"] == RunStatus.FAILED:
        return END
    if not state["clarification_assessment"].clarification_required:
        return "finalize"
    if state["clarification_round"] >= limit:
        return "unresolved"
    return "prepare"
