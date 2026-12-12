import json

from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from pydantic import TypeAdapter

from app.agent.state import AgentState, create_initial_state, merge_batches, merge_events, merge_warnings
from app.schemas import AgentExecutionEvent, BatchAnalysisResult, HiringRequest, ProviderUsage


def batch(key="b"):
    return BatchAnalysisResult(batch_id=key, posting_ids=[key], successful_ids=[key],
                               extraction_results={key: {"required": ["Python"]}}, failed_ids=[])


def event():
    return AgentExecutionEvent(run_id="r", thread_id="t", sequence_number=1, event_type="run_started",
                               node_name="start", message="Started")


def test_initial_state_isolation():
    a, b = create_initial_state("a"), create_initial_state("b")
    assert a["run_id"] != b["run_id"] and a["thread_id"] != b["thread_id"]
    assert a["created_at"].utcoffset().total_seconds() == 0
    assert set(a) == set(AgentState.__annotations__)
    for key, value in a.items():
        if isinstance(value, (list, dict)):
            assert value is not b[key]


def test_retry_reducers():
    first = batch()
    assert merge_batches([first], [first, batch("a")]) == [batch("a"), first]
    revised = first.model_copy(update={"warnings": ["retry"]})
    assert merge_batches([first], [revised]) == [revised]
    assert merge_warnings(["x"], ["x", "y"]) == ["x", "y"]
    start = event()
    assert merge_events([start], [start, event()]) == [start]


def test_checkpoint_and_safe_keys():
    state = create_initial_state("Hire", thread_id="t")
    state.update(batch_results=[batch()], hiring_request=HiringRequest(original_request="Hire"),
                 execution_events=[event()], provider_usage={"call": ProviderUsage(api_requests=1)})
    adapter = TypeAdapter(AgentState)
    payload = adapter.dump_json(state)
    assert adapter.validate_json(payload) == state
    for forbidden in ("api_key", "app_key", "secret", "client", "password", "authorization"):
        assert forbidden not in payload.decode().lower()
    assert json.loads(payload)["thread_id"] == "t"
    serializer = JsonPlusSerializer(allowed_msgpack_modules=[
        (type(obj).__module__, type(obj).__name__)
        for obj in (state["status"], state["hiring_request"], batch(), event(),
                    event().event_type, ProviderUsage())
    ])
    assert serializer.loads_typed(serializer.dumps_typed(state)) == state
