import { useQuery } from "@tanstack/react-query"
import { useSearchParams } from "react-router-dom"
import { useState } from "react"
import { ArrowUpRight } from "lucide-react"
import { eligible, read, terminal, type Model, type Session, type Snapshot } from "@/services/api"
import { Loading, Lines, Metrics, Notice, pretty, Sources } from "@/components/shared"
import { Button } from "@/components/ui/button"

function safeLink(raw?: string | null) {
  if (!raw) return
  try {
    const url = new URL(raw)
    if (
      !["https:", "http:"].includes(url.protocol) ||
      url.username ||
      url.password ||
      url.hostname === "api.adzuna.com"
    )
      return
    for (const k of url.searchParams.keys())
      if (!/^(id|job|jobid|job_id|vacancy|vacancyid|jk|gh_jid|vjk)$/i.test(k)) return
    url.hash = ""
    return url.href
  } catch {
    return
  }
}
function Pager({ offset, total, set }: { offset: number; total: number; set: (x: number) => void }) {
  return (
    <div className="row wrap">
      <small>
        {total ? offset + 1 : 0}–{Math.min(offset + 10, total)} of {total}
      </small>
      <Button className="ml-auto" disabled={!offset} onClick={() => set(offset - 10)}>
        Previous
      </Button>
      <Button disabled={offset + 10 >= total} onClick={() => set(offset + 10)}>
        Next
      </Button>
    </div>
  )
}
function Filter({
  label,
  options,
  onChange,
}: {
  label: string
  options: string[]
  onChange: (s: string) => void
}) {
  return (
    <label>
      {label}
      <select aria-label={label} onChange={(e) => onChange(e.target.value)}>
        <option value="">All</option>
        {[...new Set(options)].sort().map((k) => (
          <option key={k} value={k}>
            {pretty(k)}
          </option>
        ))}
      </select>
    </label>
  )
}
function RecordView({ r }: { r: Model["EvidenceRecord"] }) {
  return (
    <details>
      <summary>
        {r.metric_id} · {r.computed_value ?? "N/A"} {r.unit}
        <small>
          {r.supporting_count} / {r.eligible_count} postings
        </small>
      </summary>
      <small>{r.evidence_id}</small>
      <p>{r.methodology}</p>
      <Lines items={r.limitations} />
      <details className="identifiers">
        <summary>Supporting posting IDs ({r.supporting_posting_ids.length})</summary>
        <Lines items={r.supporting_posting_ids} />
      </details>
      {r.references?.map((ref, i) => {
        const url = safeLink(ref.source_url)
        return (
          <article key={i}>
            <details className="identifiers">
              <summary>
                {ref.provider} · {ref.posting_id.slice(-12)}
              </summary>
              {ref.posting_id}
            </details>
            <p>{ref.excerpt || ref.field_reference || "No excerpt supplied"}</p>
            {url && (
              <a className="link" href={url} target="_blank" rel="noopener noreferrer">
                Source <ArrowUpRight size={14} />
              </a>
            )}
          </article>
        )
      })}
    </details>
  )
}
export function Evidence({ session, snapshot }: { session: Session; snapshot?: Snapshot }) {
  const [params, setParams] = useSearchParams()
  const ids = params.getAll("id")
  const [offset, page] = useState(0)
  const [search, query] = useState(""),
    [dimension, group] = useState(""),
    [metric, select] = useState("")
  const result = useQuery({
    queryKey: ["evidence", session.run_id, dimension, metric, snapshot?.status],
    refetchInterval: terminal(snapshot) ? false : 5000,
    queryFn: async ({ signal }) => {
      const items: Model["EvidenceRecord"][] = []
      while (true) {
        const q = new URLSearchParams({ limit: "100", offset: String(items.length) })
        if (dimension) q.set("dimension", dimension)
        if (metric) q.set("metric_id", metric)
        const batch = await read<"EvidencePage">(session, "/evidence?" + q, signal)
        items.push(...batch.items)
        if (!batch.items.length || items.length >= batch.total) return items
      }
    },
  })
  const rows =
    result.data?.filter(
      (r) =>
        (!ids.length || ids.includes(r.evidence_id)) &&
        JSON.stringify(r).toLowerCase().includes(search.toLowerCase()),
    ) || []
  return (
    <div className="stack">
      <h1>Evidence explorer</h1>
      <p>Trace each metric to its supporting postings and calculation method.</p>
      {!snapshot?.report_available && (
        <Notice>Partial evidence only. Records may change until publication.</Notice>
      )}
      <section className="panel stack">
        {ids.length > 0 && (
          <Button
            className="justify-self-start"
            onClick={() => {
              setParams({})
              page(0)
            }}
          >
            Clear linked evidence ({ids.length})
          </Button>
        )}
        <div className="fields">
          <label>
            Search evidence
            <input
              type="search"
              placeholder="Evidence ID, posting or text"
              onChange={(e) => {
                query(e.target.value)
                page(0)
              }}
            />
          </label>
          <Filter
            label="Dimension"
            options={["demand", "salary", "skills", "compensation"]}
            onChange={(x) => {
              group(x)
              page(0)
            }}
          />
          <label>
            Metric ID
            <input
              type="search"
              placeholder="Exact metric ID"
              onChange={(e) => {
                select(e.target.value.trim())
                page(0)
              }}
            />
          </label>
        </div>
        {result.error ? (
          <Notice error>{result.error.message}</Notice>
        ) : result.isPending ? (
          <Loading />
        ) : (
          <>
            <div className="records">
              {rows.length ? (
                rows.slice(offset, offset + 10).map((r) => <RecordView key={r.evidence_id} r={r} />)
              ) : (
                <p>No matching evidence available.</p>
              )}
            </div>
            <Pager offset={offset} total={rows.length} set={page} />
          </>
        )}
      </section>
    </div>
  )
}
export function Audit({ session }: { session: Session }) {
  const { data: v, error } = useQuery({
    queryKey: ["audit", session.run_id],
    queryFn: ({ signal }) => read<"VerificationResult">(session, "/verification", signal),
  })
  const [offset, page] = useState(0)
  const [status, setStatus] = useState(""),
    [severity, setSeverity] = useState(""),
    [category, setCategory] = useState("")
  if (error) return <Notice error>{error.message}</Notice>
  if (!v) return <Loading />
  const claims = new Map(v.claims?.map((c) => [c.claim_id, c]))
  const checks = v.checks || []
  const rows = checks.filter(
    (c) =>
      (!status || c.status === status) &&
      (!severity || c.severity === severity) &&
      (!category || claims.get(c.claim_id)?.category === category),
  )
  return (
    <div className="stack">
      <h1>Verification audit</h1>
      <Notice error={!eligible(v)}>
        {eligible(v) ? "Publication approved" : "Publication blocked"} · Policy {v.policy_version}.
        Checks measure consistency with evidence, not factual accuracy.
      </Notice>
      <Metrics
        items={[
          ["Inspected", v.inspected],
          ["Passed", v.passed],
          ["Failed", v.failed],
          ["Unverified", v.unverified],
          ["Critical", v.critical_count],
          ["Warnings", v.warning_count],
        ]}
      />
      <section className="panel">
        <h2>Issues & corrections</h2>
        <p>
          {v.correction_attempt_count} corrections · {v.not_applicable} checks not applicable
        </p>
        <Lines items={v.issues?.map((i) => i.severity + " · " + i.description)} />
        <Lines items={v.history?.map((h) => h.strategy + " · " + h.corrected_ids?.join(", "))} />
        <Lines items={v.limitations} />
      </section>
      <section className="panel stack">
        <h2>Claim checks</h2>
        <div className="fields">
          <Filter
            label="Status"
            options={checks.map((c) => c.status)}
            onChange={(x) => {
              setStatus(x)
              page(0)
            }}
          />
          <Filter
            label="Severity"
            options={checks.map((c) => c.severity)}
            onChange={(x) => {
              setSeverity(x)
              page(0)
            }}
          />
          <Filter
            label="Claim category"
            options={v.claims?.map((c) => c.category) || []}
            onChange={(x) => {
              setCategory(x)
              page(0)
            }}
          />
        </div>
        <div className="records">
          {rows.slice(offset, offset + 10).map((c) => (
            <details key={c.check_id}>
              <summary>
                {c.claim_id}
                <small>
                  {pretty(c.status)} · {c.severity}
                </small>
              </summary>
              <p>
                {c.rule} · {c.explanation}
              </p>
              <strong>Reported</strong>
              <pre>{JSON.stringify(c.reported, null, 2)}</pre>
              <strong>Expected</strong>
              <pre>{JSON.stringify(c.expected, null, 2)}</pre>
              <Sources ids={c.evidence_ids} />
            </details>
          ))}
        </div>
        <Pager offset={offset} total={rows.length} set={page} />
      </section>
    </div>
  )
}
export function Methodology() {
  return (
    <div className="stack">
      <h1>Research methodology</h1>
      <p>
        TalentScout AI is a technical assessment prototype. Live vacancy and salary data come from{" "}
        <a href="https://www.adzuna.co.uk/">The Adzuna API</a>. TalentScout AI calculates the statistics.
        Offline demonstrations use synthetic data. Review the{" "}
        <a href="https://developer.adzuna.com/docs/terms_of_service">Adzuna API terms</a> before sharing results.
      </p>
      <p>How TalentScout turns a hiring request into an auditable market brief.</p>
      <ol className="diagram">
        {["FastAPI", "LangGraph", "LLM + Adzuna", "Analytics", "Verification", "Market brief"].map(
          (x) => (
            <li key={x}>{x}</li>
          ),
        )}
      </ol>
      {[
        [
          "Define the market",
          "LangGraph checkpoints your request, pauses for missing details and presents a search plan for review when enabled. Responses resume the same thread.",
        ],
        [
          "Collect and filter",
          "The model selects approved job searches through a constrained tool. Adzuna returns listings. Exact and near duplicates are removed, relevance is scored and limited retries can adapt the search within scope.",
        ],
        [
          "Measure demand and pay",
          "Counts describe the retained sample. Salary statistics use compatible normalized employer disclosures. Provider estimates are separate. Missing pay, unknown units and small samples limit comparison.",
        ],
        [
          "Extract skills",
          "The model reads batches of eligible descriptions. The pipeline validates supporting excerpts and normalizes aliases. Failed extractions are excluded from frequency denominators.",
        ],
        [
          "Assess confidence",
          "Policy rules use supporting counts, coverage and data limitations to grade evidence strength. Job ads measure demand. They cannot independently establish candidate supply or predict hiring success.",
        ],
        [
          "Verify and publish",
          "The system checks structured claims against evidence, attempts bounded corrections and can use deterministic report generation. Unresolved critical failures block publication. Interpretations still require human judgment.",
        ],
      ].map(([h, p], i) => (
        <section className="panel" key={h}>
          <h2>
            0{i + 1} · {h}
          </h2>
          <p>{p}</p>
        </section>
      ))}
    </div>
  )
}
