"""One in-process checkpoint chain and resume lock per thread."""

from threading import Lock

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph.types import Command, StateSnapshot

from app import schemas as s
from app.agent.graph import build_graph, exchange_for
from app.agent.state import AgentState, create_initial_state
from app.config import Settings
from app.schemas.common import ExecutionEventType, RunStatus, SeniorityLevel, WorkMode


def config(thread_id: str) -> dict:
    return {"configurable": {"thread_id": thread_id}, "recursion_limit": 32}


class AgentService:
    """Keep this service alive across start, inspection and resume."""

    def __init__(self, settings: Settings | None = None):
        types = (RunStatus, ExecutionEventType, SeniorityLevel, WorkMode,
                 s.HiringRequest, s.ResearchReadyRequest, s.ClarificationResult,
                 s.ClarificationExchange, s.AgentExecutionEvent, s.ProviderUsage)
        serializer = JsonPlusSerializer(allowed_msgpack_modules=[
            (cls.__module__, cls.__name__) for cls in types
        ])
        self.saver = InMemorySaver(serde=serializer)
        self.graph = build_graph(settings or Settings(), self.saver)
        self._locks: dict[str, Lock] = {}

    def start(self, request: str) -> AgentState:
        state = create_initial_state(request)
        thread = state["thread_id"]
        lock = self._locks[thread] = Lock()
        with lock:
            self.graph.invoke(state, config(thread))
            return self.state(thread)

    def snapshot(self, thread: str) -> StateSnapshot:
        if thread not in self._locks:
            raise KeyError("Unknown thread")
        return self.graph.get_state(config(thread))

    def state(self, thread: str) -> AgentState:
        return self.snapshot(thread).values

    def status(self, thread: str) -> RunStatus:
        return self.state(thread)["status"]

    def pending(self, thread: str) -> dict | None:
        interrupts = self.snapshot(thread).interrupts
        return interrupts[0].value if interrupts else None

    def resume(self, thread: str, answers: list[dict]) -> AgentState:
        lock = self._locks.get(thread)
        if lock is None:
            raise KeyError("Unknown thread")
        if not lock.acquire(blocking=False):
            raise RuntimeError("Run is busy")
        try:
            saved = self.snapshot(thread)
            if not saved.interrupts or saved.values["status"] != RunStatus.AWAITING_CLARIFICATION:
                raise RuntimeError("Run is not awaiting clarification")
            exchange = exchange_for(saved.values, answers)
            validated = [a.model_dump(mode="json") for a in exchange.answers]
            self.graph.invoke(Command(resume=validated), config(thread))
            return self.state(thread)
        finally:
            lock.release()
