import { useEffect, useRef, useState } from "react"
import { useMutation } from "@tanstack/react-query"
import { Link } from "react-router-dom"
import {
  ArrowRight,
  ArrowUpRight,
  ChartNoAxesColumn,
  BriefcaseBusiness,
  Building2,
  ChevronDown,
  CodeXml,
  Coins,
  Cpu,
  FileText,
  Layers,
  MapPin,
  ScanSearch,
  ShieldCheck,
  ShieldHalf,
  SlidersHorizontal,
  type LucideIcon,
} from "lucide-react"
import { Button } from "@/components/ui/button"
import { Notice } from "@/components/shared"
import { start, offline, type Model, type Session } from "@/services/api"

const examples = [
  ["Data Analyst", "Bangalore, India", ChartNoAxesColumn],
  ["Engineer", "Texas", Cpu],
  ["Senior Python Developer", "Pune", CodeXml],
  ["Cybersecurity Analyst", "London", ShieldHalf],
] as const
const fields = [
  [
    "Seniority",
    "seniority",
    BriefcaseBusiness,
    "Any seniority",
    ["Intern", "Entry", "Junior", "Mid", "Senior", "Lead", "Principal", "Executive"],
  ],
  ["Work mode", "work_mode", Building2, "Any work mode", ["Remote", "Hybrid", "Onsite"]],
  [
    "Currency",
    "preferred_currency",
    Coins,
    "Local currency",
    "INR USD GBP EUR CAD AUD NZD SGD JPY BRL ZAR CHF PLN MXN AED CNY".split(" "),
  ],
] as const
function Signal() {
  return (
    <svg className="signal" viewBox="0 0 480 160" aria-hidden>
      <defs>
        <linearGradient id="signal">
          <stop stopColor="#6366f1" stopOpacity="0" />
          <stop offset=".43" stopColor="#7779f8" />
          <stop offset="1" stopColor="#14b8a6" />
        </linearGradient>
      </defs>
      {Array.from({ length: 29 }, (_, i) => (
        <path
          key={i}
          d={`M0 ${85 + i * 2} C110 ${130 - i * 3} 147 ${10 + i * 6} 238 ${75 + i * 2} S360 ${-40 + i * 7} 490 ${35 + i * 3}`}
          fill="none"
          stroke="url(#signal)"
          strokeWidth="1.9"
          strokeDasharray=".1 6"
          strokeLinecap="round"
        />
      ))}
    </svg>
  )
}
export default function Workspace({
  onStart,
  busy,
  previous,
}: {
  onStart: (s: Session) => void
  busy: boolean
  previous: boolean
}) {
  const [text, setText] = useState("")
  const [extra, setExtra] = useState(false)
  const [error, setError] = useState("")
  const retry = useRef({ body: "", key: "" })
  const ref = useRef<HTMLFormElement>(null)
  const submit = useMutation({
    mutationFn: (body: Model["Start"]) => start(body, retry.current.key),
    gcTime: 0,
    onSuccess: ({ run_id, capability }) => onStart({ run_id, capability }),
  })
  useEffect(() => {
    const reset = () => {
      ref.current?.reset()
      setText("")
      setExtra(false)
      setError("")
      ref.current?.querySelector("textarea")?.focus()
    }
    window.addEventListener("new-request", reset)
    return () => window.removeEventListener("new-request", reset)
  }, [])
  return (
    <>
      <div className="hero">
        <Signal />
        <div className="eyebrow">
          <span />
          Talent intelligence
        </div>
        <h1>Research workspace</h1>
        <p>Evidence-driven intelligence. Smarter hiring decisions.</p>
      </div>
      {busy ? (
        <Notice>
          You already have research in progress. <Link to="/activity">Open live activity →</Link>
        </Notice>
      ) : (
        <form
          ref={ref}
          className="panel composer"
          onSubmit={(e) => {
            e.preventDefault()
            if (submit.isPending) return
            if (!text.trim()) {
              setError("Describe a hiring request to get started.")
              return
            }
            const body: Model["Start"] = {
              original_request: (offline ? "SYNTHETIC ONLY - " : "") + text.trim(),
            }
            const values = Object.fromEntries(
              [...new FormData(e.currentTarget)].filter(([, v]) => String(v).trim()),
            )
            Object.assign(body, values)
            if (Object.values(body).join("").length > 4000) {
              setError("Keep the combined request and preferences within 4,000 characters.")
              return
            }
            const serialized = JSON.stringify(body)
            if (retry.current.body !== serialized)
              retry.current = { body: serialized, key: crypto.randomUUID() }
            setError("")
            submit.mutate(body)
          }}
        >
          <div className="row">
            <div className="titleIcon">
              <ScanSearch size={21} />
            </div>
            <h2>
              <label htmlFor="request">Hiring request</label>
            </h2>
            <button
              type="button"
              className={"subtle ml-auto " + (extra ? "selected" : "")}
              aria-expanded={extra}
              onClick={() => setExtra(!extra)}
            >
              <SlidersHorizontal size={15} />
              Preferences
            </button>
          </div>
          <div className="inputBox">
            <textarea
              id="request"
              value={text}
              maxLength={4000}
              aria-invalid={!!error}
              onChange={(e) => {
                setText(e.target.value)
                setError("")
              }}
              placeholder="Describe the role, location, and skills you’re hiring for…"
            />
            <span>{text.length.toLocaleString()} / 4,000</span>
          </div>
          <div className="fields">
            {fields.map(([label, key, Icon, empty, options]) => (
              <label key={key}>
                {label}
                <div className="selectBox">
                  <Icon />
                  <select name={key} defaultValue="">
                    <option value="">{empty}</option>
                    {options.map((x) => (
                      <option key={x} value={key === "preferred_currency" ? x : x.toLowerCase()}>
                        {x}
                      </option>
                    ))}
                  </select>
                  <ChevronDown />
                </div>
              </label>
            ))}
          </div>
          {extra && (
            <div className="fields">
              {[
                ["job_role", "Role"],
                ["location", "Location"],
                ["industry", "Industry"],
              ].map(([name, label]) => (
                <label key={name}>
                  {label}
                  <input name={name} maxLength={150} placeholder="Optional" />
                </label>
              ))}
            </div>
          )}
          {(error || submit.error) && <Notice error>{error || submit.error?.message}</Notice>}
          <div className="actions">
            <span>
              <ShieldCheck size={17} />
              {previous
                ? "Starting replaces this tab’s previous run."
                : "Review the search plan before data collection."}
            </span>
            <Button className="primary" disabled={submit.isPending}>
              {submit.isPending ? "Starting…" : "Start Research"}
              <ArrowRight size={17} />
            </Button>
          </div>
        </form>
      )}
      {!busy && (
        <section className="examples">
          <h2>Try an example</h2>
          <div className="examplesGrid">
            {examples.map(([role, place, Icon], i) => (
              <button
                key={role}
                onClick={() => {
                  setText(role + " in " + place)
                  setError("")
                  ref.current?.querySelector("textarea")?.focus()
                }}
              >
                <span className={"tile t" + i}>
                  <Icon size={19} />
                </span>
                <ArrowUpRight size={16} className="corner" />
                <strong>{role}</strong>
                <small>
                  <MapPin size={13} />
                  {place}
                </small>
              </button>
            ))}
          </div>
        </section>
      )}
      <section className="how">
        <div className="row justify-between">
          <h2>How research works</h2>
          <Link className="link" to="/methodology">
            View methodology <ArrowRight size={14} />
          </Link>
        </div>
        <div className="steps">
          {(
            [
              [ScanSearch, "Define scope", "Clarify the role and review a search plan."],
              [Layers, "Analyze postings", "Filter job ads and analyze demand, pay and skills."],
              [FileText, "Verify findings", "Check claims against evidence before publication."],
            ] satisfies [LucideIcon, string, string][]
          ).map(([Icon, title, description]) => (
            <div key={title}>
              <Icon size={19} />
              <div>
                <strong>{title}</strong>
                <p>{description}</p>
              </div>
            </div>
          ))}
        </div>
      </section>
    </>
  )
}
