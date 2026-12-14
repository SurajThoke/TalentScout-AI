# TalentScout AI · Evidence for hiring decisions

Customer success managers often need to advise a client on hiring before the client has settled on a precise role. A search for “Engineer in Texas” can mix software and mechanical jobs, distorting both skill frequencies and pay estimates. I built TalentScout AI to clarify the request, collect relevant job ads and produce a brief that shows which recommendations the sample supports and where the evidence runs out.

## Why I chose LangGraph

The next step depends on what the system learns. A request may need clarification, a search may return too few relevant ads, or a draft may fail verification. I chose LangGraph because conditional edges make those decisions explicit and let the workflow revisit individual steps without restarting a sequential chain.

A typed `AgentState` carries the request, approval, search attempts and evidence between nodes. I use Pydantic schemas to constrain model outputs, including search proposals and report drafts. Through LangChain, the model selects `search_jobs` calls. The backend validates their arguments against the approved scope and remaining budget before querying Adzuna.

## Where the user decides

When the role or location is ambiguous, a LangGraph interrupt pauses the run. For the Texas request, the manager can specify “Software Engineer” while keeping the statewide search. The graph reassesses the answer and can pause again for search plan approval. Both interactions use `Command(resume=...)` with the original thread ID, so the manager’s decisions stay attached to the checkpointed research state.

## How the brief earns its conclusions

After each retrieval round, the system normalizes postings, removes duplicates and checks title and geographic relevance. Borderline matches stay outside the analytical sample. If evidence is insufficient, the graph can try another approved title or page. Retry, HTTP request and posting limits bound the search.

Python computes demand and salary statistics deterministically. Skill extraction runs in token-limited batches and checks supporting excerpts against the supplied descriptions. Confidence reflects sample size, coverage and data quality. Truncated ads can hide requirements, so skill counts describe observed mentions.

Live vacancy and salary data come from [The Adzuna API](https://www.adzuna.co.uk/). If pay is missing or its source is unknown, the brief can still describe demand while withholding an employer-disclosed benchmark. Without comparable candidate supply data, hiring difficulty remains uncertain.

Before publication, the verifier recomputes analytics and checks figures, references and confidence against retained evidence. If draft validation fails, a deterministic fallback brief goes through the same verification process. Unresolved critical failures block export. These checks assess internal consistency. Source accuracy and interpretation still require human judgment.

## Production priorities

API quotas constrain sample size, and the in-memory checkpointer loses paused runs on restart. I would add durable checkpoints with per-user access controls, seek richer pay and candidate supply data, and evaluate relevance and skill recall against independently labelled postings across roles and regions.
