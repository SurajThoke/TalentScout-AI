"""Worker hooks."""
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from threading import Event, BoundedSemaphore
from time import perf_counter
from typing import Callable

from langgraph.graph import StateGraph


@dataclass
class Runtime:
    stop: Event
    slots: BoundedSemaphore
    notify: Callable
    clients: list


current: ContextVar[Runtime | None] = ContextVar("research", default=None)


class Stopped(Exception):
    pass


def checkpoint():
    runtime = current.get()
    if runtime and runtime.stop.is_set():
        raise Stopped()
    return runtime


@contextmanager
def provider_slot():
    runtime = checkpoint()
    if not runtime:
        yield
        return
    while not runtime.slots.acquire(timeout=.25):
        checkpoint()
    try:
        checkpoint()
        yield
    finally:
        runtime.slots.release()


def tool_started():
    if runtime := checkpoint():
        runtime.notify("execute", "tool_call_started", "Searching job listings.")


class ObservedGraph(StateGraph):
    """Instrument registered actions including Send workers without changing checkpoints."""

    def add_node(self, node, action, **kwargs):
        def observed(state):
            runtime = checkpoint()
            if not runtime:
                return action(state)
            start = perf_counter()
            runtime.notify(node, "node_started", f"Started {node}.")
            if node == "extract_skills":
                runtime.notify(node, "batch_extraction_started", f"Started batch {state['batch_id']}.")
            update = action(state)
            elapsed = perf_counter() - start
            if node == "extract_skills":
                runtime.notify(node, "batch_extraction_completed", f"Finished batch {state['batch_id']}.", elapsed)
            runtime.notify(node, "node_completed", f"Finished {node}.", elapsed, update)
            return update

        return super().add_node(node, observed, **kwargs)
