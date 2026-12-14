"""Resolve observations in quality order without splicing posting fields."""

import re
from collections import defaultdict
from urllib.parse import urlsplit

from app.schemas.preparation import Duplicate, Observation


def norm(value):
    return " ".join(re.findall(r"[\w+#]+", (value or "").casefold()))


def rank(obs):
    p = obs.posting
    return (not p.source_url, -len(p.description or ""), not p.company_name, not p.location,
            not p.published_at, not (p.salary and not p.salary.range_issue),
            not (p.salary and p.salary.source != "unknown"), p.posting_id,
            p.model_dump_json(), obs.call)


def keys(p):
    yield ("internal", p.posting_id)
    if p.provider_job_id:
        yield ("provider", p.provider.casefold(), p.provider_job_id)
    if p.source_url and p.url_identity_safe:
        parts = urlsplit(p.source_url)
        if parts.query or parts.path.strip("/").lower() not in {"", "jobs", "job", "redirect", "search"}:
            yield ("url", p.source_url)


def content_match(p, q, threshold):
    if p.published_at and q.published_at and abs((p.published_at - q.published_at).total_seconds()) > 172800:
        return None
    for field in ("work_mode", "employment_type", "seniority"):
        a, b = getattr(p, field), getattr(q, field)
        if a and b and a != b:
            return None
    left, right = norm(p.description), norm(q.description)
    if len(left.split()) < 8 or len(right.split()) < 8:
        return None
    if norm(p.title) == norm(q.title) and left == right:
        return "fingerprint", 1.0
    if sorted(norm(p.title).split()) != sorted(norm(q.title).split()):
        return None
    a, b = set(left.split()), set(right.split())
    if (len(a & b) < 15 or re.findall(r"\d+", left) != re.findall(r"\d+", right)
            or (p.salary and q.salary and p.salary != q.salary)):
        return None
    score = len(a & b) / len(a | b)
    if score >= threshold:
        return "near", score


def identity_groups(ordered):
    """Union exact keys first so a later observation can link two earlier IDs."""
    parent = list(range(len(ordered)))
    seen = {}

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i, obs in enumerate(ordered):
        for key in keys(obs.posting):
            a, b = root(i), root(seen.setdefault(key, i))
            parent[max(a, b)] = min(a, b)
    return [root(i) for i in range(len(ordered))]


def resolve(observations: list[Observation], threshold: float):
    canonical, duplicates = [], []
    ordered = sorted(observations, key=rank)
    groups = identity_groups(ordered)
    winners, blocks = {}, defaultdict(list)
    for i, obs in enumerate(ordered):
        p = obs.posting
        block = (norm(p.company_name), norm(p.location).replace("bengaluru", "bangalore"), p.country_code,
                 tuple(map(norm, p.location_area[:2])))
        winner = winners.get(groups[i])
        score = None
        if winner:
            shared = set(keys(p)) & set(keys(winner.posting))
            method = "url" if shared and all(k[0] == "url" for k in shared) else "identity"
        if not winner and block[0] and block[1]:
            for candidate in blocks[block]:
                match = content_match(p, candidate.posting, threshold)
                if match:
                    winner = candidate
                    method, score = match
                    break
        if not winner:
            canonical.append(obs)
            blocks[block].append(obs)
            winner = obs
        else:
            q = winner.posting
            reason = {"identity": "Linked provider, internal or vacancy identities", "url": "Same vacancy link",
                      "fingerprint": "Same employer, location, title and description",
                      "near": "Aligned employer, location and title with high token overlap"}[method]
            if p.salary and q.salary and p.salary != q.salary:
                reason += ". Salary differs, retained canonical values only"
            duplicates.append(Duplicate(canonical_id=q.posting_id, duplicate_id=p.posting_id,
                                        canonical_call=winner.call, duplicate_call=obs.call,
                                        method=method, similarity=score, explanation=reason))
        winners[groups[i]] = winner
    return canonical, duplicates
