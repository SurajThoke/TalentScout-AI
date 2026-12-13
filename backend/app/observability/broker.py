"""Event loop owns the journal. Subscribers only retain a cursor."""
import asyncio
from collections import deque
from datetime import datetime, timezone

from app.schemas.execution import AgentExecutionEvent


def now():
    return datetime.now(timezone.utc)


class Broker:
    def __init__(self, initial, limit):
        self.run_id = initial["run_id"]
        self.thread = initial["thread_id"]
        self.updated = self.created = initial["created_at"]
        self.sequence = 0
        self.events = deque(maxlen=limit)
        self.changed = asyncio.Event()
        self.closed = False

    def emit(self, kind, message, node="run", duration=None, source=None):
        if self.closed:
            return
        self.sequence += 1
        event = source or AgentExecutionEvent(
            run_id=self.run_id, thread_id=self.thread, sequence_number=self.sequence,
            event_type=kind, node_name=node, message=message, duration_seconds=duration)
        public = event.model_copy(update={"sequence_number": self.sequence})
        data = public.model_dump_json(exclude={"thread_id"})
        self.events.append((self.sequence, f"id: {self.sequence}\nevent: {event.event_type}\ndata: {data}\n\n"))
        self.updated = now()
        self.changed.set()
        self.changed = asyncio.Event()

    def close(self):
        self.closed = True
        self.changed.set()

    async def stream(self, cursor, heartbeat):
        while True:
            # Capture the wake-up and journal slice before yielding control.
            wake = self.changed
            if self.events and cursor < self.events[0][0] - 1:
                yield 'event: reset\ndata: {"snapshot_required":true}\n\n'
                return
            frames = [item for item in self.events if item[0] > cursor]
            for cursor, frame in frames:
                yield frame
            if self.closed and cursor >= self.sequence:
                return
            try:
                await asyncio.wait_for(wake.wait(), heartbeat)
            except TimeoutError:
                yield ": heartbeat\n\n"
