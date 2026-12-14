import { useMutation, useQuery } from "@tanstack/react-query"
import { Link } from "react-router-dom"
import { Printer, Download } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Lines, Loading, Notice, pct, pretty, Sources } from "@/components/shared"
import { Confidence, Demand, Pay, Skills, money } from "@/components/Analytics"
import { market, PlanDetails } from "@/components/Review"
import { read, download, eligible, type Session, type Snapshot, type Model } from "@/services/api"

function Notes({ b }: { b: Model["MarketBrief"] }) {
  const n = b.run_notes
  return (
    <details className="panel notes">
      <summary>Research notes & methodology</summary>
      <p>Original request · {n.original_request}</p>
      <p>
        Final scope · {b.request?.job_role}, {market(b.request?.location, b.request?.country_code)}
      </p>
      {n.clarification_history.map((h) => (
        <article key={h.round_number}>
          <strong>Round {h.round_number}</strong>
          {h.questions.map((q) => (
            <p key={q.question_id}>
              {q.question} ·{" "}
              {h.answers?.find((a) => a.question_id === q.question_id)?.answer ?? "Unanswered"}
            </p>
          ))}
        </article>
      ))}
      <h3>
        Search plan ·{" "}
        {n.approval?.approved
          ? n.approval.edited_plan
            ? "Edited and approved"
            : "Approved"
          : "No approval recorded"}
      </h3>
      <PlanDetails plan={n.search_plan} />
      <p>
        {n.retries} retries · {n.quality?.duplicates ?? "N/A"} duplicates ·{" "}
        {n.relevant_postings_analysed} relevant postings analyzed · {n.quality?.borderline ?? "N/A"} borderline ·{" "}
        {n.quality?.irrelevant ?? "N/A"} irrelevant · {n.quality?.insufficient_information ?? "N/A"} with insufficient information
      </p>
      {n.search_attempts.map((a) => (
        <article key={a.attempt_number}>
          Attempt {a.attempt_number} · {a.status} · {a.returned_postings} returned ·{" "}
          {a.broadening_reason}
          <Lines items={a.parameters.map((p) => p.keyword + " · " + p.location + " · page " + p.page)} />
          <Lines items={a.warnings} />
        </article>
      ))}
      <p>{n.stop_reason}</p>
      <p>
        Salary disclosure {pct(b.compensation?.disclosure_percentage)} · Skill extraction{" "}
        {pct(b.skills?.extraction_coverage)}
      </p>
      <p>
        {b.generation?.method} · Research reference{" "}
        {n.reference_time ? new Date(n.reference_time).toLocaleString() : "N/A"}
      </p>
      <Lines items={[...n.assumptions, ...n.warnings, ...n.limitations]} />
    </details>
  )
}
export default function Brief({ session, snapshot }: { session: Session; snapshot: Snapshot }) {
  const { data: b, error } = useQuery({
    queryKey: ["brief", session.run_id],
    queryFn: ({ signal }) => read<"MarketBrief">(session, "/report", signal),
  })
  const save = useMutation({ mutationFn: (format: "json" | "markdown") => download(session, format) })
  if (error) return <Notice error>{error.message}</Notice>
  if (!b) return <Loading />
  if (!eligible(b.verification) || b.generation?.verification !== "verified")
    return (
      <Notice error>
        Publication blocked. <Link to="/verification">Inspect verification</Link>
      </Notice>
    )
  const outlook = b.hiring_outlook
  const provisional = "provisional" in outlook && outlook.provisional
  const n = b.run_notes
  return (
    <div className="stack report">
      <div className="row wrap">
        <Link to="/verification" className="badge">
          Verified · View audit
        </Link>
        <div className="row wrap ml-auto controls">
          {(["json", "markdown"] as const).map((k) => (
            <Button key={k} disabled={save.isPending} onClick={() => save.mutate(k)}>
              <Download size={15} />
              {k === "json" ? "JSON" : "Markdown"}
            </Button>
          ))}
          <Button onClick={() => window.print()}>
            <Printer size={15} />
            Print
          </Button>
        </div>
      </div>
      {save.error && <Notice error>{save.error.message}</Notice>}
      <div>
        <h1>{n.search_plan.primary_title}</h1>
        <p>
          {market(n.search_plan.location, n.search_plan.country_code)} · {n.search_plan.max_age_days}-day
          window · Completed {new Date(snapshot.updated_at).toLocaleString()}
        </p>
      </div>
      {n.original_request.startsWith("SYNTHETIC ONLY") ? (
        <strong className="synthetic">Synthetic demonstration · No live market data</strong>
      ) : (
        <p>
          Technical assessment prototype · Vacancy and salary data from{" "}
          <a href="https://www.adzuna.co.uk/">The Adzuna API</a>
        </p>
      )}
      <section className="panel">
        <h2>Executive summary</h2>
        <p>{b.summary}</p>
        <small>{[b.generation.method, b.generation.fallback_reason].filter(Boolean).join(" · ")}</small>
      </section>
      <div className="kpis">
        {(
          [
            ["Relevant postings", b.demand?.total_relevant_unique, "demand.total_relevant_unique"],
            ["Identifiable employers", b.demand?.unique_employers, "demand.unique_employers"],
            [
              "Median annual pay",
              money(b.compensation?.median, b.compensation?.currency),
              "compensation.salary",
            ],
          ] as const
        ).map(([label, value, id]) => (
          <section className="panel" key={id}>
            <small>{label}</small>
            <h2>{value ?? "N/A"}</h2>
            <Confidence c={b.confidence?.[id]} />
          </section>
        ))}
      </div>
      <section className="panel">
        <h2>
          Hiring outlook · {outlook.level}
          {provisional ? " (provisional fallback)" : ""}
        </h2>
        <p>
          {outlook.confidence} confidence · {outlook.reason}
        </p>
        {"missing_indicators" in outlook && (
          <p>Missing supply indicators · {outlook.missing_indicators.join(", ") || "None listed"}</p>
        )}
        <Lines items={outlook.limitations} />
        <h3>Major limitations</h3>
        <Lines items={b.limitations?.filter((l) => l.severity === "major").map((l) => l.description)} />
      </section>
      <div className="row wrap controls">
        {["Demand", "Compensation", "Skills", "Recommendations"].map((x) => (
          <a key={x} className="chip" href={"#" + x}>
            {x}
          </a>
        ))}
      </div>
      <div id="Demand">
        <Demand b={b} />
      </div>
      <div id="Compensation">
        <Pay b={b} />
      </div>
      <div id="Skills">
        <Skills b={b} />
      </div>
      <section id="Recommendations" className="panel stack">
        <h2>Hiring recommendations</h2>
        {b.recommendations.items?.map((r) => (
          <article key={r.recommendation_id}>
            <h3>
              {pretty(r.category)} · {r.status}
            </h3>
            <strong>
              {Array.isArray(r.value)
                ? r.value.join(", ")
                : r.value && typeof r.value === "object"
                  ? money(r.value.minimum, r.value.currency) +
                    " – " +
                    money(r.value.maximum, r.value.currency) +
                    " " +
                    r.value.period
                  : (r.value ?? "N/A")}
            </strong>
            <p>{r.text}</p>
            <small>
              {r.confidence} confidence · {r.supporting_count} postings
            </small>
            <Lines items={r.limitations} />
            <Sources ids={r.evidence_ids} />
          </article>
        ))}
      </section>
      <section className="panel">
        <h2>Findings & evidence</h2>
        {Object.values(b.insights)
          .flat()
          .map((r, i) => (
            <article key={i}>
              <p>{r.text}</p>
              <Sources ids={r.evidence_ids} />
            </article>
          ))}
      </section>
      <Notes b={b} />
    </div>
  )
}
