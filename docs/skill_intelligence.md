# Phase 8 skill intelligence

Use --skills or SKILLS_ENABLED=true to extend the existing approved research run.
The default preserves the Phase 7 call budget. The workflow ends at SkillAnalysis.
Confidence, outlook, a final brief and dashboard rendering remain future work.

## Running from the repository root

~~~powershell
.\backend\.venv\Scripts\python.exe -m pytest backend\tests -q
.\backend\.venv\Scripts\python.exe -m pip check
.\backend\.venv\Scripts\python.exe backend\scripts\test_agent.py --skills-demo
.\backend\.venv\Scripts\python.exe backend\scripts\test_agent.py --skills-smoke "Python Developer in Bangalore, India"
~~~

Only the last command accesses live providers. It uses the existing Gemini and
Adzuna configuration, one search request of up to five results and at most one
skill invocation. Answer clarification and approval prompts as usual. Intake,
planning and selection consume separate Gemini calls. The synthetic demo drives
250 fixture rows through retrieval, preparation, local analytics and extraction
with both providers mocked. Its timings do not predict provider latency.

## Population and request

Only finalized canonical dataset.postings enter the planner. Eligibility requires
a description containing a word character after removing common secret patterns,
URLs and currency amounts. A short explicit skill can be useful. Missing descriptions
reduce dataset coverage. Free-text redaction is heuristic. The model receives
only the internal ID, shortened title and selected description in a JSON user
message. A separate system instruction treats all fields as untrusted, forbids
following embedded instructions, and gives short examples of explicit, negated
and alternative requirements. No tools are bound to extraction.

SkillBatchExtraction supplies Gemini's JSON schema. The envelope identifies the
batch and contains one PostingSkillExtraction per ID. Each has ok or failed
status and a list of ExtractedSkill objects with original name, category,
requirement, literal excerpt and conditional flag. Validate rows independently
to preserve the valid subset. Reject missing, duplicate and foreign identities,
invalid labels, unsupported names and quotes outside the exact selected text.
Whitespace may vary. Check name boundaries including + and #. An ok result
with an empty list is a success. A malformed row can be retried.

## Capacity and execution

Settings are listed in backend/.env.example. Sort IDs and greedily pack at most
SKILL_BATCH_SIZE (25). Estimate the serialized input at one token per two UTF-8
bytes plus 1,400 for instructions, schema and formatting. This is a conservative
English prose estimate, not billing telemetry. Dense text can exceed it. Cap
estimated input at SKILL_MAX_ESTIMATED_INPUT_TOKENS (12,000) and configured input TPM.
Reserve 128 output tokens plus 600 per posting within SKILL_MAX_OUTPUT_TOKENS
(8,192). Set the ceiling to fit the selected model. With the default reserve, 13 postings fit the output budget even when the
count ceiling is 25. A run of 250 short postings needs 20 initial calls.
Very skill-dense responses
can still truncate. Keep up to SKILL_MAX_DESCRIPTION_CHARS (6,000) contiguous characters per
description, favoring the first qualifications, requirements or skills heading.
The checkpoint preserves selected text and truncated IDs. Oversize singletons
remain in the plan with blocked IDs. There is no 200-row cutoff. Retrieval
allows up to 1,000 rows with the corresponding configuration.

The [graph](state_design.md) dispatches one LangGraph Send per active batch.
Only its ID and rows enter the worker. Each returns a BatchAnalysisResult delta.
The reducer replaces matching IDs and sorts the merged results. The scheduler
runs after the entire wave, records actual starts and durations, and issues
the next wave or aggregates. Events appear in logical wave order. Unique
sequence slots prevent duplicate events. The runtime semaphore also bounds
concurrent extraction across threads of the same compiled graph.

SKILL_MAX_CONCURRENCY defaults to two. Set SKILL_MAX_CONCURRENCY=1 or
ENABLE_PARALLEL_SKILL_EXTRACTION=false for sequential execution.
SKILL_TOP_N (20) caps the technical and soft skill lists. Full frequencies,
classification rankings and evidence remain available. The CLI shows the top ten.
Earlier SKILL_WORKERS, SKILL_CHARS, SKILL_INPUT_TOKENS, SKILL_OUTPUT_TOKENS,
SKILL_ATTEMPTS and SKILL_CALLS names remain accepted as aliases. Parallelism
does not reduce total calls. Configure SKILL_RPM and SKILL_TPM for the share
of Gemini quota available to extraction. Zero disables that rolling 60-second
limit. The limiter reserves estimated input tokens and requests per graph
instance. Allow headroom for other services, graph instances and earlier
Gemini nodes. No runtime locks or clients are checkpointed.

The SDK receives one attempt per invocation. SKILL_MAX_TOTAL_LLM_CALLS (24) includes recovery.
SKILL_MAX_BATCH_ATTEMPTS (two maximum) bounds attempts per posting. Only unresolved IDs
enter a child batch. Malformed or too-large responses can split into two
children if budget permits. Timeouts and transient errors use bounded recovery.
Rate limits trigger a shared two-second pause. Authentication or configuration
failures stop subsequent waves. In-flight requests may finish. Recorded usage
comes from provider metadata when available. The process-local checkpointer
cannot guarantee exactly-once external billing across process crashes.

## Interpretation and evidence

Whole-name case folding and whitespace normalization precede exact alias
lookup. Keep punctuation and avoid fuzzy matching. ML expands only with
supporting context. Known names have deterministic categories. Unknown names
use the most common validated category with alphabetical tie-breaking.
Mentions and excerpts survive in batch results. Negated requirements are
filtered heuristically. Alternatives and conditionals are unspecified.
For conflicting mentions, explicit required wins over preferred, then
unspecified. Each posting contributes once to exactly one stack per skill.

Compute percentages as 100 times the following ratios. Zero denominators
produce null. Failed and unprocessed postings do not establish skill absence.

| Measure | Numerator | Denominator |
| --- | --- | --- |
| Extraction coverage | Successful IDs | Eligible IDs |
| Dataset coverage | Successful IDs | All relevant IDs |
| Mention, required or preferred | Unique supporting IDs for that measure | Successful IDs |
| Observed dataset percentage | Unique supporting IDs | All relevant IDs |
| Category reach | Union of IDs supporting skills in category | Successful IDs |

Rank by global set size descending, then name. Category reach can overlap.
Use frequencies and classification_counts for stacked bars, required and
preferred for separate rankings, technical and soft for filtered rankings,
category_counts for reach, and the ID partitions for coverage. Batch results
show individual attempts. A failed parent can have successful children.

The skills.* ledger hashes metric identity, sorted supporting IDs and population.
Each record includes the denominator, method, limitations and posting references.
Skill and category references carry one checked excerpt per posting, with
additional excerpts in the ranked rows. A missing public link leaves an
internal reference. Coverage references identify postings without inventing
quotes for empty lists. Source verification checks the available description.
The LLM can miss skills or misunderstand context even when the quote is
genuine. Frequencies describe the analysed sample. Frequent mentions establish
neither mandatory requirements nor availability of qualified candidates.
