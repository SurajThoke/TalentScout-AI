# Synthetic assessment samples

Both public runs use invented postings, employers, descriptions and salaries. **No finding here describes a real labour market.** The live research runs are separate, privately retained artifacts. Their original directories are Git-ignored pending redistribution clearance. The public samples were generated independently.

**The assessment team must confirm whether these synthetic demonstrations satisfy the requirement for live research reports.**

| Scenario | Graph path | Files |
| --- | --- | --- |
| Data Analyst in Bangalore, India | Clear request → plan approval → research | [Markdown](public/clear_request/market_brief.md) · [JSON](public/clear_request/market_brief.json) |
| Engineer in Texas | Clarification → Software Engineer → plan approval → research | [Markdown](public/ambiguous_request/market_brief.md) · [JSON](public/ambiguous_request/market_brief.json) · [Clarification exchange](public/ambiguous_request/clarification.json) |

## What ran

The [generator](../evaluations/generate_public_samples.py) uses the offline evaluation harness and the application’s LangGraph service. It prefixes each request with `SYNTHETIC ONLY`. The Texas run pauses at the clarification interrupt. The script answers the actual question using its checkpointed question ID, then resumes the same thread. Both plans receive scripted approval before retrieval.

Model responses, tool selections and HTTP responses are scripted. Each fixture supplies 16 postings with explicit synthetic annual pay metadata. The graph processes four skill batches of four, computes statistics and confidence, generates recommendations and verifies the brief. Report synthesis is disabled deliberately, so the recorded method is **Deterministic fallback**. There are no live provider calls or model-generated claims of market demand.

The JSON files use the application's Pydantic `MarketBrief` schema. Each Markdown file is rendered from the corresponding verified brief. Evidence counts describe fixture support. Verification checks consistency with those fixtures. Source URLs, publication dates and comparable candidate supply are unavailable. Interpretation still requires review.

## Reproduce offline

After [installing the backend dependencies](../README.md#run-locally-on-windows), run from the repository root in PowerShell. This replaces only the five public example files. No API credentials are needed.

```powershell
.\backend\.venv\Scripts\python.exe -B evaluations\generate_public_samples.py
```

The generator blocks outbound socket connections and checks interrupts, approval, schema validation and export consistency. Run IDs, timestamps, verification digests and durations can change between runs.
