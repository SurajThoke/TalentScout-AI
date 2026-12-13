import type { ReactNode } from "react"
import { Link } from "react-router-dom"
import { ArrowUpRight, Info } from "lucide-react"
export const pretty = (str: string) => str.replaceAll("_", " ").replace(/^./, (a) => a.toUpperCase())
export const pct = (value?: number | null) =>
  value == null ? "N/A" : value.toLocaleString(undefined, { maximumFractionDigits: 1 }) + "%"
export function Notice({ children, error = false }: { children: ReactNode; error?: boolean }) {
  return (
    <div role={error ? "alert" : "status"} className={"notice " + (error ? "error" : "")}>
      <Info size={17} />
      <div>{children}</div>
    </div>
  )
}
export function Loading() {
  return (
    <div className="panel loading" role="status">
      Loading research…
    </div>
  )
}
export function Lines({ items }: { items?: string[] }) {
  return items?.length ? (
    <ul className="lines">
      {items.map((s, i) => (
        <li key={i}>{s}</li>
      ))}
    </ul>
  ) : null
}
export function Metrics({ items }: { items: [string, ReactNode][] }) {
  return (
    <dl className="metrics">
      {items.map(([label, value]) => (
        <div key={label}>
          <dt>{label}</dt>
          <dd>{value ?? "N/A"}</dd>
        </div>
      ))}
    </dl>
  )
}
export function Sources({ ids }: { ids?: string[] }) {
  return ids?.length ? (
    <Link className="link" to={"/evidence?" + new URLSearchParams(ids.map((id) => ["id", id]))}>
      Inspect evidence ({ids.length}) <ArrowUpRight size={14} />
    </Link>
  ) : null
}
