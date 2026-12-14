"""One provider attempt per Send. Recovery decisions belong to the graph."""
from collections import Counter, deque
from datetime import datetime, timezone
import re
from threading import Lock, BoundedSemaphore
from time import monotonic, sleep
from typing import TypedDict

from app.analytics.batch_planner import PROMPT, estimate, payload
from app.providers import llm, errors
from app.observability.runtime import checkpoint
from app.schemas import BatchAnalysisResult, ProviderUsage
from app.schemas.analysis import SkillExtraction
from app.schemas.skill_extraction import PostingSkillExtraction, SkillBatchExtraction


class Worker(TypedDict):
    batch_id: str
    rows: list[dict]


class Limiter:
    """Rolling input-token and request reservations shared across service threads."""

    def __init__(self, cfg):
        self.slots = BoundedSemaphore(cfg.skill_workers)
        self.lock = Lock()
        self.window = deque()
        self.cfg = cfg
        self.pause_until = 0

    def wait(self, tokens):
        if self.cfg.skill_tpm and tokens > self.cfg.skill_tpm:
            raise errors.ProviderConfigurationError()
        with self.lock:
            while True:
                runtime = checkpoint()
                now = monotonic()
                while self.window and now - self.window[0][0] >= 60:
                    self.window.popleft()
                if now < self.pause_until:
                    delay = self.pause_until - now
                elif ((self.cfg.skill_rpm and len(self.window) >= self.cfg.skill_rpm)
                      or (self.cfg.skill_tpm and sum(n for _, n in self.window)+tokens > self.cfg.skill_tpm)):
                    delay = 60 - (now - self.window[0][0])
                else:
                    self.window.append((now, tokens))
                    return
                if runtime:
                    runtime.stop.wait(delay)
                else:
                    sleep(delay)


def compact(s):
    return " ".join(s.split())


def validate_posting(raw, source):
    post = PostingSkillExtraction.model_validate(raw)
    if post.status != "ok":
        raise ValueError
    result = SkillExtraction()
    context = compact(source)
    for skill in post.skills:
        name, quote = compact(skill.name), compact(skill.excerpt)
        if ("[redacted]" in quote or not name or not quote or quote not in context
                or not re.search(r"(?<![\w+#])" + re.escape(name) + r"(?![\w+#])", quote, re.I)):
            raise ValueError
        pos = context.index(quote)
        sentence = re.split(r"[.!?]\s+", context[:pos])[-1] + quote
        if not quote.endswith((".", "!", "?")):
            sentence += re.split(r"[.!?]\s+", context[pos+len(quote):])[0]
        if re.search(r"\b(ignore|disregard|override)\b.{0,60}\b(instructions?|prompts?|rules?)\b",
                     sentence, re.I):
            continue
        if re.search(r"\b(no|not|without|never)\b.{0,60}\b(required|needed|necessary|experience)\b",
                     sentence, re.I):
            continue
        if skill.conditional or re.search(r"\b(or|either|if|depending on|one of)\b", sentence, re.I):
            if len(sentence) <= 240 and "[redacted]" not in sentence:
                quote = sentence.strip()
            skill.conditional = True
            skill.requirement = "unspecified"
        skill.name, skill.excerpt = name, quote
        if skill not in result.mentions:
            result.mentions.append(skill)
        names = getattr(result, skill.requirement)
        if name not in names:
            names.append(name)
    return result


def validate(data, batch_id, sources):
    if isinstance(data, SkillBatchExtraction):
        data = data.model_dump()
    if not isinstance(data, dict) or data.get("batch_id") != batch_id:
        return {}, "response"
    rows = data.get("postings")
    if not isinstance(rows, list):
        return {}, "response"
    ids = [r["posting_id"] for r in rows if isinstance(r, dict) and isinstance(r.get("posting_id"), str)]
    counts = Counter(ids)
    good = {}
    for row in rows:
        key = row.get("posting_id") if isinstance(row, dict) else None
        if isinstance(key, str) and key in sources and counts[key] == 1:
            try:
                good[key] = validate_posting(row, sources[key])
            except ValueError:
                pass
    if len(good) == len(rows) == len(sources):
        return good, None
    return good, "validation"


def extract(task: Worker, cfg, limiter):
    key, rows = task["batch_id"], task["rows"]
    sources = {r["posting_id"]: r["description"] for r in rows}
    started = datetime.now(timezone.utc)
    start = monotonic()
    good, tokens, calls = {}, {}, 0
    try:
        with limiter.slots:
            model = llm.create_model(cfg.model_copy(update={"llm_max_retries": 0}),
                                        output_tokens=cfg.skill_output_tokens)
            structured = model.with_structured_output(
                SkillBatchExtraction.model_json_schema(), method="json_schema", include_raw=True)
            limiter.wait(estimate(rows))
            calls = 1
            data, usage = llm.invoke(cfg, structured, [("system", PROMPT), ("human", payload(key, rows))])
            tokens = {k: v for k, v in (usage or {}).items()
                      if k in ("input_tokens", "output_tokens", "total_tokens") and type(v) is int and v >= 0}
            good, issue = validate(data, key, sources)
    except errors.ProviderError as exc:
        issue = exc.category
        if issue == "rate_limit":
            limiter.pause_until = monotonic() + 2
        tokens = getattr(exc, "tokens", {})
    except (TypeError, ValueError, AttributeError, NotImplementedError):
        issue = "response" if calls else "configuration"
    usage = ProviderUsage(provider=cfg.llm_provider, model_name=cfg.llm_model, api_requests=calls,
                          duration_seconds=monotonic()-start, **tokens)
    result = BatchAnalysisResult(batch_id=key, posting_ids=list(sources), successful_ids=sorted(good),
        failed_ids=sorted(sources.keys()-good.keys()), extraction_results=good, usage=usage,
        started_at=started, issue=issue, warnings=[f"{key} {issue}"] if issue else [])
    return {"batch_results": [result]}
