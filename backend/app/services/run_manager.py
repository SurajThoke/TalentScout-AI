"""Single-loop registry. Only graph invocation and checkpoint I/O run in workers."""
import asyncio
from collections import deque
from hashlib import sha256
import logging
import secrets
from threading import BoundedSemaphore, Event
from time import monotonic

from langgraph.types import Command

from app.agent.graph import exchange_for
from app.agent.nodes.planning import decision
from app.agent.state import create_initial_state
from app.api.errors import Conflict
from app.observability.broker import Broker, now
from app.observability.runtime import Runtime, current
from app.providers.errors import ProviderError
from app.schemas import HiringRequest
from app.schemas.api import Pending, Problem, Snapshot
from app.schemas.common import RunStatus as S
from app.services.agent import AgentService, config
from app.services.report_export import authorize

log = logging.getLogger(__name__)
PAUSED = {S.AWAITING_CLARIFICATION, S.AWAITING_PLAN_APPROVAL}
EDGES = {
    S.CREATED: {S.RUNNING},
    S.RUNNING: PAUSED | {S.COMPLETED, S.FAILED, S.CANCELLING, S.CANCELLED},
    S.AWAITING_CLARIFICATION: {S.RUNNING, S.CANCELLING},
    S.AWAITING_PLAN_APPROVAL: {S.RUNNING, S.CANCELLING},
    S.CANCELLING: {S.CANCELLED},
}
# These events have more precise live hooks or are decided by the manager.
SKIP = {"node_started", "node_completed", "run_started", "run_failed", "run_completed",
        "batch_extraction_started", "batch_extraction_completed", "tool_call_started"}


class Run(Broker):
    def __init__(self, initial, limit, key, digest):
        super().__init__(initial, limit)
        self.key, self.digest = key, digest
        self.token = secrets.token_urlsafe(32)
        self.status = S.CREATED
        self.stage = "created"
        self.stop = Event()
        self.task = self.pending = self.reason = None
        self.collected = self.relevant = self.planned = None
        self.finished = 0
        self.state = initial
        self.evidence = []

    def transition(self, status):
        if status not in EDGES.get(self.status, set()):
            raise Conflict("invalid_transition", "Run cannot perform this action.")
        self.status = status
        self.stage = status.value
        self.updated = now()

    def progress(self, node, kind, message, duration=None, update=None):
        self.stage = node
        if update:
            if "raw_postings" in update:
                self.collected = len(update["raw_postings"])
            if "relevant_postings" in update:
                self.relevant = len(update["relevant_postings"])
            if "skill_plan" in update:
                self.planned = len(update["skill_plan"]["initial"])
            if "evidence_records" in update:
                self.evidence = update["evidence_records"]
            for event in update.get("execution_events", []):
                if event.event_type not in SKIP:
                    self.emit(None, None, source=event)
        if kind == "batch_extraction_completed":
            self.finished += 1
        self.emit(kind, message, node, duration)

    def snapshot(self):
        audit = self.state.get("verification_result")
        return Snapshot(run_id=self.run_id, status=self.status, stage=self.stage,
                        created_at=self.created, updated_at=self.updated,
                        elapsed_seconds=((self.updated if self.closed else now()) - self.created).total_seconds(),
                        latest_sequence=self.sequence, pending_interrupt=self.pending and self.pending.interrupt_type,
                        collected=self.collected, relevant=self.relevant, batches_planned=self.planned,
                        batch_attempts_finished=self.finished, report_available=self.status == S.COMPLETED,
                        verification_status=audit and audit.status, reason=self.reason)

    def finish(self, status, code, message, retryable=False):
        self.transition(status)
        self.pending = None
        if status != S.COMPLETED:
            self.reason = Problem(code=code, message=message, run_id=self.run_id, retryable=retryable)
        self.emit("run_" + status.value, message)
        self.close()

    def cancel(self):
        self.transition(S.CANCELLING)
        self.pending = None
        self.stop.set()
        self.emit("run_cancelling", "Cancellation requested.")
        if not self.task:
            self.finish(S.CANCELLED, "cancelled", "Research cancelled.")


class Manager:
    def __init__(self, settings):
        self.cfg = settings.model_copy(update={"reports_enabled": True, "skills_enabled": True})
        self.agent = AgentService(self.cfg, stop_on_failure=True)
        self.slots = BoundedSemaphore(settings.provider_concurrency)
        self.runs = {}
        self.expired = deque(maxlen=settings.max_retained_runs)
        self.starts = deque()
        self.closing = False
        self.sweeper = asyncio.create_task(self.sweep())

    def capacity(self):
        if self.closing:
            raise Conflict("shutdown", "Service stopping.", 503)
        if sum(r.task is not None for r in self.runs.values()) >= self.cfg.max_active_runs:
            raise Conflict("busy", "All research workers are busy.", 429, retryable=True)

    def start(self, body, session, key):
        request = HiringRequest.model_validate(body.model_dump())
        fields = request.model_dump(mode="json", exclude_none=True)
        if sum(len(x) for v in fields.values() for x in (v if isinstance(v, list) else [v])) > self.cfg.max_request_chars:
            raise Conflict("too_long", "Hiring request exceeds character limit.", 422)
        if self.cfg.public_demo:
            request = HiringRequest(original_request="SYNTHETIC ONLY - Hire a Python Developer")
        digest = sha256(request.model_dump_json().encode()).digest()
        scope = None
        if key:
            if not session:
                raise Conflict("session_required", "Supply a random X-Client-Session with Idempotency-Key.", 422)
            scope = sha256(f"{session}:{key}".encode()).digest()
            for run in self.runs.values():
                if run.key == scope:
                    if run.digest != digest:
                        raise Conflict("key_conflict", "Key already used for another request.")
                    return run
        self.capacity()
        while self.starts and monotonic() - self.starts[0] >= 3600:
            self.starts.popleft()
        if len(self.starts) >= self.cfg.starts_per_hour or len(self.runs) >= self.cfg.max_retained_runs:
            raise Conflict("capacity", "Research capacity reached. Try again later.", 429, retryable=True)
        initial = create_initial_state(request.original_request)
        initial["hiring_request"] = request
        run = Run(initial, self.cfg.max_run_events, scope, digest)
        self.runs[run.run_id] = run
        self.starts.append(monotonic())
        self.launch(run, initial)
        run.emit("run_started", "Research started.")
        return run

    def resume(self, run, body):
        if not run.pending or run.pending.interrupt_id != body.interrupt_id:
            raise Conflict("stale_interrupt", "No matching pending interrupt.", run_id=run.run_id)
        data = body.model_dump(mode="json")["response"]
        if isinstance(data, list):
            length = sum(len(row["answer"]) for row in data)
        else:
            length = len(data.get("feedback") or "")
        if length > self.cfg.max_request_chars:
            raise Conflict("too_long", "Response exceeds character limit.", 422, run.run_id)
        try:
            if run.status == S.AWAITING_CLARIFICATION:
                exchange_for(run.state, data)
            else:
                decision(run.state, data, self.cfg)
        except (ValueError, TypeError):
            raise Conflict("invalid_response", "Check question IDs, answers or plan edits.", 422, run.run_id)
        self.capacity()
        self.launch(run, Command(resume=data))

    def launch(self, run, value):
        run.transition(S.RUNNING)
        run.pending = None
        run.task = asyncio.create_task(self.execute(run, value))

    def invoke(self, run, value, loop):
        clients = []
        token = current.set(Runtime(run.stop, self.slots,
                                    lambda *args: loop.call_soon_threadsafe(run.progress, *args), clients))
        try:
            cfg = config(run.thread)
            graph = self.agent.graph
            graph.invoke(value, cfg)
            saved = graph.get_state(cfg)
            if saved.values.get("publication_eligible"):
                authorize(saved.values["final_brief"])
            return saved
        finally:
            current.reset(token)
            for client in clients:
                try:
                    client.close()
                except Exception:
                    log.warning("Provider cleanup failed for %s", run.run_id)

    async def execute(self, run, value):
        try:
            saved = await asyncio.to_thread(self.invoke, run, value, asyncio.get_running_loop())
            state = run.state = saved.values
            if run.stop.is_set() or state["status"] == S.CANCELLED:
                run.finish(S.CANCELLED, "cancelled", "Research cancelled.")
            elif saved.interrupts:
                item = saved.interrupts[0]
                payload = item.value
                actions = ["answer", "cancel"] if state["status"] == S.AWAITING_CLARIFICATION else [
                    "approve", "edit", "reject", "cancel"]
                run.pending = Pending(interrupt_id=item.id, allowed_actions=actions, **{
                    k: payload[k] for k in ("interrupt_type", "payload", "limits", "editable_fields",
                                            "clarification_round")})
                run.transition(state["status"])
                run.emit("interrupt", "Waiting for " + run.pending.interrupt_type + ".")
            elif state["status"] in {S.FAILED, S.UNRESOLVED}:
                self.research_failure(run, state)
            elif state["publication_eligible"] and state["verification_result"] == state["final_brief"].verification:
                run.finish(S.COMPLETED, "published", "Audited report available.")
            elif state["verification_result"]:
                run.finish(S.FAILED, "verification_blocked", "Verification blocked publication.")
            else:
                self.research_failure(run, state)
        except Exception as exc:
            if run.stop.is_set():
                run.finish(S.CANCELLED, "cancelled", "Research cancelled.")
            else:
                log.error("Run %s failed at %s (%s)", run.run_id, run.stage, type(exc).__name__)
                run.finish(S.FAILED, "internal", "Research execution failed.")
        finally:
            run.task = None

    @staticmethod
    def research_failure(run, state):
        outcomes = {attempt.outcome for attempt in state["search_attempts"]}
        for error in ProviderError.__subclasses__():
            if error.message in state["errors"] or error.category in outcomes:
                run.finish(S.FAILED, error.category, error.message,
                           error.category in {"timeout", "rate_limit", "unavailable"})
                return
        run.finish(S.FAILED, "research_failed", "Unable to complete research. Check the hiring scope.")

    async def cleanup(self):
        for run in list(self.runs.values()):
            if run.task or (now() - run.updated).total_seconds() < self.cfg.retention_minutes * 60:
                continue
            if run.pending:
                run.cancel()
            if run.closed:
                self.runs.pop(run.run_id)
                self.expired.append(run.run_id)
                await asyncio.to_thread(self.agent.saver.delete_thread, run.thread)

    async def sweep(self):
        while True:
            await asyncio.sleep(15)
            try:
                await self.cleanup()
            except Exception as exc:
                log.error("Retention cleanup failed (%s)", type(exc).__name__)

    async def shutdown(self):
        self.closing = True
        self.sweeper.cancel()
        await asyncio.gather(self.sweeper, return_exceptions=True)
        tasks = []
        for run in self.runs.values():
            if not run.closed and not run.stop.is_set():
                run.cancel()
            if run.task:
                tasks.append(run.task)
        if tasks:
            _, pending = await asyncio.wait(tasks, timeout=30)
            if pending:
                log.warning("%d workers still draining at shutdown", len(pending))
        for run in self.runs.values():
            run.close()
