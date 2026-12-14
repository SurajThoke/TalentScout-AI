import { useEffect, useRef, useState } from "react"
import { Link } from "react-router-dom"
import { Activity, Check, Circle, Pause, TriangleAlert } from "lucide-react"
import { motion } from "motion/react"
import { Button } from "@/components/ui/button"
import { Loading, Metrics, Notice, pretty } from "@/components/shared"
import { Review } from "@/components/Review"
import { terminal, type Entry } from "@/services/api"
import type { Run } from "@/hooks/useRun"
const stages = [
  ["Intake", "begin intake"],
  ["Clarification", "prepare clarify reassess unresolved"],
  ["Plan approval", "finalize plan approve"],
  ["Job retrieval", "select execute finish adapt"],
  [
    "Deduplication & relevance",
    "deduplicate evaluate_relevance assess_quality assess_sufficiency finalize_evidence",
  ],
  ["Demand analytics", "analyze_demand"],
  ["Compensation analytics", "normalize_salaries analyze_compensation build_evidence"],
  ["Skill intelligence", "prepare_skills schedule_skills extract_skills aggregate_skills"],
  [
    "Confidence assessment",
    "evaluate_confidence build_uncertainty determine_outlook validate_confidence",
  ],
  ["Report generation", "prepare_report generate_brief validate_brief fallback finalize_brief"],
  ["Evidence verification", "verify_brief correct_brief verification_fallback finalize_verified_brief"],
]
const filters = {
  All: /.*/,
  Graph: /^node_|^run_/,
  Tools: /tool|api_completed|retry/,
  Human: /clarification|approval|plan|interrupt/,
  Analytics: /salary|demand|compensation|skill|batch|confidence|analytics/,
  Verification: /verification|claim|correction|publication/,
  Warnings: /warning|failed|critical|blocked|fallback|insufficient/,
}
function Inspector({ entries }: { entries: Entry[] }) {
  const [filter, set] = useState<keyof typeof filters>("All")
  const [follow, toggle] = useState(true)
  const [expanded, setExpanded] = useState(false)
  const ref = useRef<HTMLDivElement>(null)
  function scroll() {
    if (follow && ref.current) ref.current.scrollTop = ref.current.scrollHeight
  }
  useEffect(scroll, [follow, filter, entries, expanded])
  return (
    <details className="panel" onToggle={(event) => setExpanded(event.currentTarget.open)}>
      <summary>Execution inspector · {entries.length} events</summary>
      <div className="row wrap">
        <select
          aria-label="Event filter"
          value={filter}
          onChange={(e) => set(e.target.value as keyof typeof filters)}
        >
          {Object.keys(filters).map((x) => (
            <option key={x}>{x}</option>
          ))}
        </select>
        <Button onClick={() => toggle(!follow)}>{follow ? "Pause" : "Resume"} auto-scroll</Button>
      </div>
      <div className="events" ref={ref} tabIndex={0}>
        {expanded &&
          entries
            .filter((e) => filters[filter].test(e.event_type))
            .map((e) => (
              <article key={e.sequence_number}>
                <small>
                  #{e.sequence_number} ·{" "}
                  {e.timestamp ? new Date(e.timestamp).toLocaleTimeString() : "N/A"} · {e.node_name}{" "}
                  {e.duration_seconds != null && " · " + e.duration_seconds.toFixed(3) + " s"}
                </small>
                <strong>{e.event_type}</strong> {e.message}
                {e.metadata && (
                  <small>
                    {Object.entries(e.metadata)
                      .filter(([, v]) => v != null)
                      .map(([k, v]) => pretty(k) + ": " + v)
                      .join(" · ")}
                  </small>
                )}
              </article>
            ))}
      </div>
    </details>
  )
}
export default function Live({ run }: { run: Run }) {
  const { snapshot: s, status, pending, action, connection, entries } = run
  if (!s) return status.error ? null : <Loading />
  const end = terminal(s),
    last = entries.at(-1)
  const history = entries.filter(
    (e) => e.event_type === "node_started" || e.event_type === "node_completed",
  )
  const current = history.at(-1)?.node_name
  const relevance = entries.filter((e) => e.event_type === "relevance_completed").at(-1)
  const index = stages.findIndex(([, nodes]) => nodes.split(" ").includes(current || ""))
  const gap = (entries[0]?.sequence_number ?? 1) > 1 || (!entries.length && s.latest_sequence > 0)
  return (
    <div className="stack">
      <div className="row wrap">
        <h1>Live activity</h1>
        <motion.span
          key={s.status}
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          className="badge"
          data-status={s.status}
          role="status"
        >
          {pretty(s.status)}
        </motion.span>
        {!end && (
          <Button
            className="ml-auto"
            disabled={action.isPending || s.status === "cancelling"}
            onClick={() => action.mutate(undefined)}
          >
            {s.status === "cancelling" ? "Cancelling…" : "Cancel research"}
          </Button>
        )}
      </div>
      {s.reason && (
        <Notice error={s.status === "failed"}>
          {s.reason.code === "rate_limit"
            ? "Provider quota exhausted. Try again later."
            : s.reason.message}{" "}
          {s.reason.code === "verification_blocked" && <Link to="/verification">Review audit</Link>}{" "}
          <Link to="/">New research</Link>
        </Notice>
      )}
      {action.error && !end && <Notice error>{action.error.message}</Notice>}
      {s.pending_interrupt &&
        (pending.data ? (
          <Review
            key={pending.data.interrupt_id}
            pending={pending.data}
            disabled={action.isPending}
            send={(v) => action.mutate(v)}
          />
        ) : pending.error ? (
          <Notice error>
            {pending.error.message}{" "}
            <button
              onClick={() => {
                pending.refetch()
                status.refetch()
              }}
            >
              Refresh
            </button>
          </Notice>
        ) : (
          <Loading />
        ))}
      {s.report_available && (
        <Notice>
          Verified brief ready. <Link to="/brief">Open market brief →</Link>
        </Notice>
      )}
      <section className="panel stack">
        <div className="row wrap">
          <Activity size={20} />
          <h2>{pretty(s.stage)}</h2>
          <small className="ml-auto">Stream · {end ? "Closed" : connection}</small>
        </div>
        <Metrics
          items={[
            [
              "Elapsed",
              Math.floor(s.elapsed_seconds / 60) + "m " + Math.floor(s.elapsed_seconds % 60) + "s",
            ],
            ["Collected", s.collected],
            ["Relevant", s.relevant],
            ["Batch attempts", s.batch_attempts_finished],
            ["Planned batches", s.batches_planned],
            [
              "Search retries",
              gap ? null : entries.filter((e) => e.event_type === "adaptive_retry_started").length,
            ],
          ]}
        />
        {s.status === "running" && <progress aria-label="Research in progress" />}
        {relevance && relevance !== last && <p>{relevance.message}</p>}
        <p>{last?.message || "Waiting for execution events."}</p>
      </section>
      <section className="panel">
        <h2>Research stages</h2>
        {gap && <p>Earlier events unavailable. Showing retained activity only.</p>}
        <ol className="timeline">
          {stages.map(([name, nodes], i) => {
            const matches = (e: Entry) => nodes.split(" ").includes(e.node_name)
            const seen = history.filter(matches)
            const reasons = [...new Set(entries
              .filter((e) => matches(e) && filters.Warnings.test(e.event_type))
              .map((e) => e.message))]
            const warning = reasons.length > 0
            const active = index === i
            const state =
              active && s.status === "failed"
                ? "Failed"
                : active && s.status === "cancelled"
                  ? "Cancelled"
                  : active && s.pending_interrupt
                    ? "Paused"
                    : active && !end
                      ? pretty(s.status)
                      : warning
                        ? "Warning"
                        : seen.at(-1)?.event_type === "node_completed"
                          ? "Completed"
                          : gap
                            ? "Unknown"
                            : end || i < index
                              ? "Skipped"
                              : "Pending"
            const Icon =
              state === "Completed"
                ? Check
                : state === "Paused"
                  ? Pause
                  : ["Warning", "Failed"].includes(state)
                    ? TriangleAlert
                    : Circle
            return (
              <li key={name} data-state={state}>
                <Icon size={16} />
                {state === "Warning" ? (
                  <details>
                    <summary>{name}</summary>
                    {reasons.map((message) => <p key={message}>{message}</p>)}
                  </details>
                ) : name}
                <small>{state}</small>
              </li>
            )
          })}
        </ol>
      </section>
      <Inspector entries={entries} />
    </div>
  )
}
