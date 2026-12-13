import { useState } from "react"
import { BarChart, Bar, ResponsiveContainer, XAxis, YAxis, Tooltip, CartesianGrid } from "recharts"
import { Lines, Metrics, pct, pretty, Sources } from "./shared"
import type { Model } from "@/services/api"
type Brief = Model["MarketBrief"]
export function Confidence({ c }: { c?: Model["ConfidenceAssessment"] }) {
  if (!c) return null
  return (
    <details className="confidence">
      <summary>
        {c.level} confidence · {c.supporting_sample_size}/{c.eligible_sample_size}
      </summary>
      <p>
        Evidence coverage {pct(c.coverage_percentage)} · {c.justification}
      </p>
      <Lines items={[...c.rules, ...c.downgrade_reasons, ...(c.limitations || [])]} />
      <Sources ids={c.evidence_ids} />
    </details>
  )
}
function Ranking({
  title,
  rows,
  color = "#6366f1",
}: {
  title: string
  rows: [string, number][]
  color?: string
}) {
  const data = rows.slice(0, 10).map(([name, count]) => ({ name, count }))
  return (
    <section className="rank">
      <h3>{title}</h3>
      {data.length && data.some((r) => r.count) ? (
        <>
          <ResponsiveContainer width="100%" height={Math.max(130, 46 + data.length * 32)}>
            <BarChart data={data} layout="vertical" margin={{ right: 15, top: 8 }}>
              <CartesianGrid horizontal={false} stroke="#e2e8f0" />
              <XAxis
                type="number"
                allowDecimals={false}
                tick={{ fontSize: 11 }}
                axisLine={false}
                tickLine={false}
              />
              <YAxis
                type="category"
                dataKey="name"
                width={112}
                tickFormatter={(x) => (x.length > 16 ? x.slice(0, 15) + "…" : x)}
                tick={{ fontSize: 11 }}
                axisLine={false}
                tickLine={false}
              />
              <Tooltip cursor={{ fill: "#f1f5f9" }} />
              <Bar
                dataKey="count"
                name="Postings"
                fill={color}
                radius={[0, 4, 4, 0]}
                maxBarSize={18}
                isAnimationActive={false}
              />
            </BarChart>
          </ResponsiveContainer>
          <details>
            <summary>Posting counts · View table</summary>
            <table>
              <tbody>
                {data.map((d) => (
                  <tr key={d.name}>
                    <th>{d.name}</th>
                    <td>{d.count}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </details>
        </>
      ) : (
        <p>No observations available.</p>
      )}
    </section>
  )
}
export function Demand({ b }: { b: Brief }) {
  const d = b.demand
  return (
    <section className="panel stack">
      <h2>Demand in the sample</h2>
      {!d?.total_relevant_unique ? (
        <p>No relevant postings available.</p>
      ) : (
        <>
          <p>Counts represent individual postings. Freshness measures age at collection, not growth.</p>
          <div className="charts">
            <Ranking
              title="Posting age · days"
              rows={Object.entries(d.freshness_buckets || {}).map(([k, v]) => [pretty(k), v])}
            />
            <Ranking
              title="Top employers"
              color="#0d9488"
              rows={(d.employers || []).map((r) => [r.display_name, r.count])}
            />
            <Ranking
              title="Observed titles"
              rows={(d.titles || []).map((r) => [r.display_name, r.count])}
            />
            <Ranking
              title="Locations"
              color="#0d9488"
              rows={Object.entries(d.distributions?.location || {}).sort((a, b) => b[1] - a[1])}
            />
          </div>
          <Lines items={d.limitations} />
        </>
      )}
    </section>
  )
}
export function money(n?: number | null, currency?: string | null) {
  if (n == null || !Number.isFinite(n)) return "N/A"
  return new Intl.NumberFormat(undefined, {
    ...(currency && /^[A-Z]{3}$/.test(currency) ? { style: "currency", currency } : {}),
    maximumFractionDigits: 0,
  }).format(n)
}
export function Pay({ b }: { b: Brief }) {
  const c = b.compensation
  if (!c)
    return (
      <section className="panel">
        <h2>Compensation</h2>
        <p>Salary data unavailable.</p>
      </section>
    )
  const fmt = (v?: number | null) => money(v, c.currency)
  const stats = [c.minimum, c.percentile_25, c.median, c.percentile_75, c.maximum]
  const [min, q1, mid, q3, max] = stats as number[]
  const x = (n: number) => 10 + (580 * (n - min)) / (max - min)
  return (
    <section className="panel stack">
      <h2>Employer-disclosed compensation</h2>
      <p>
        {c.currency ?? "N/A"} · {c.period ?? "Period unavailable"} · {c.usable_normalized} usable
        observations · {pct(c.disclosure_percentage)} disclosed
      </p>
      {stats.every((x) => x != null) && max > min && (
        <svg
          role="img"
          aria-label="Minimum, middle 50 percent, median and maximum. Values below."
          viewBox="0 0 600 60"
          stroke="#4f46e5"
          strokeWidth="2"
        >
          <path d="M10 30H590M10 18V42M590 18V42" />
          <rect x={x(q1)} y="8" width={x(q3) - x(q1)} height="44" fill="#e0e7ff" rx="3" />
          <path d={"M" + x(mid) + " 8V52"} strokeWidth="4" />
        </svg>
      )}
      <Metrics
        items={[
          ["Minimum", fmt(min)],
          ["25th percentile", fmt(q1)],
          ["Median", fmt(mid)],
          ["75th percentile", fmt(q3)],
          ["Maximum", fmt(max)],
        ]}
      />
      <p>Middle 50% · {c.middle_50 ? c.middle_50.map(fmt).join(" – ") : "N/A"}</p>
      <Confidence c={b.confidence?.["compensation.salary"]} />
      <h3>Provider estimates · separate sample</h3>
      <p>
        {c.provider_estimated} estimated ({pct(c.estimated_percentage)}) · Median{" "}
        {money(c.estimates?.median, c.estimates?.currency)} {c.estimates?.period}
      </p>
      <p>{c.estimates?.limitation}</p>
      <p>{c.methodology}</p>
      <Lines items={c.limitations} />
    </section>
  )
}
export function Skills({ b }: { b: Brief }) {
  const [kind, set] = useState("mentioned"),
    [group, choose] = useState("All")
  const s = b.skills
  const rows =
    (kind === "required" ? s?.required : kind === "preferred" ? s?.preferred : s?.frequencies)?.filter(
      (r) =>
        group === "All" || (group === "Technical" ? s?.technical : s?.soft)?.includes(r.canonical_name),
    ) || []
  return (
    <section className="panel stack">
      <h2>Skill intelligence</h2>
      <p>
        {s?.successfully_analysed ?? "N/A"} of {s?.total_eligible ?? "N/A"} eligible descriptions
        analyzed · {pct(s?.extraction_coverage)} coverage · {s?.failed_extractions ?? "N/A"} failed.
        Frequencies use successfully analyzed descriptions only.
      </p>
      <div className="row wrap controls">
        <select aria-label="Skill requirement" onChange={(e) => set(e.target.value)}>
          <option value="mentioned">All skills</option>
          <option value="required">Required</option>
          <option value="preferred">Preferred</option>
        </select>
        <select aria-label="Skill group" onChange={(e) => choose(e.target.value)}>
          <option>All</option>
          <option>Technical</option>
          <option>Soft</option>
        </select>
      </div>
      <Ranking
        title="Top skills by supporting postings"
        rows={rows.map((r) => [r.canonical_name, r.supporting_count])}
      />
      {rows.map((r) => (
        <article key={r.canonical_name}>
          <strong>
            {r.canonical_name} · {pct(r.percentage)}
          </strong>
          <p>
            {r.supporting_count}/{r.eligible_analysed} postings · Required{" "}
            {r.classification_counts?.required ?? "N/A"} · Preferred{" "}
            {r.classification_counts?.preferred ?? "N/A"}
          </p>
          <Confidence c={b.confidence?.["skills." + kind + "." + r.canonical_name]} />
        </article>
      ))}
      <Lines items={s?.limitations} />
    </section>
  )
}
