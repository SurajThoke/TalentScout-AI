import { useState } from "react"
import { Check, Pencil } from "lucide-react"
import { Button } from "./ui/button"
import { Metrics, pretty } from "./shared"
import type { Model } from "@/services/api"
type Plan = Model["SearchPlan"]
export function market(location?: string | null, code?: string | null) {
  if (!location || !code) return location || code
  const country = new Intl.DisplayNames(["en"], { type: "region" }).of(code)
  const suffix = location.split(",").at(-1)?.trim().toLowerCase()
  return suffix === code.toLowerCase() || suffix === country?.toLowerCase()
    ? location
    : `${location}, ${code}`
}
export function PlanDetails({ plan: p }: { plan: Plan }) {
  return (
    <>
      <Metrics
        items={[
          ["Primary role", p.primary_title],
          ["Location", market(p.location, p.country_code)],
          ["Title variants", p.alternative_titles?.join(", ") || "None"],
          ["Seniority", p.seniority || "Any"],
          ["Work mode", p.work_mode || "Any"],
          ["Currency", p.preferred_currency],
          ["Publication window", p.max_age_days + " days"],
          ["Target postings", p.target_postings],
          ["Minimum relevant", p.min_relevant_postings],
          ["Industry", p.industry],
          ["Skills", p.required_skills?.join(", ") || "Any"],
          ["Constraints", p.additional_constraints],
        ]}
      />
      <p>{p.strategy}</p>
    </>
  )
}
export function Review({
  pending,
  send,
  disabled,
}: {
  pending: Model["Pending"]
  send: (input: Model["Resume"]) => void
  disabled: boolean
}) {
  const [answers, set] = useState<Record<string, string>>({})
  const [editing, edit] = useState(false)
  const payload = pending.payload
  const respond = (response: Model["Resume"]["response"]) =>
    send({ interrupt_id: pending.interrupt_id, response })
  if ("clarification_required" in payload) {
    const questions = payload.questions || []
    const valid = questions.every((q) => !q.required || answers[q.question_id]?.trim())
    return (
      <form
        className="panel review"
        onSubmit={(e) => {
          e.preventDefault()
          if (valid && !disabled)
            respond(
              questions
                .filter((q) => answers[q.question_id]?.trim())
                .map((q) => ({ question_id: q.question_id, answer: answers[q.question_id].trim() })),
            )
        }}
      >
        <h2>Clarify your request · Round {pending.clarification_round}</h2>
        <p>{payload.explanation}</p>
        {questions.map((q) => (
          <div key={q.question_id}>
            <label>
              {q.question}
              {q.required ? " *" : ""}
              <input
                required={q.required}
                value={answers[q.question_id] || ""}
                maxLength={4000}
                onChange={(e) => set({ ...answers, [q.question_id]: e.target.value })}
              />
            </label>
            <div className="row wrap">
              {q.suggested_answers?.map((a) => (
                <button
                  className="chip"
                  key={a}
                  type="button"
                  onClick={() => set({ ...answers, [q.question_id]: a })}
                >
                  {a}
                </button>
              ))}
            </div>
          </div>
        ))}
        <Button disabled={!valid || disabled} className="primary">
          Submit answers
        </Button>
      </form>
    )
  }
  const keys = (["target_postings", "min_relevant_postings", "max_age_days"] as const).filter((k) =>
    pending.editable_fields.includes(k),
  )
  const plan = { ...payload }
  if (editing) for (const k of keys) plan[k] = Number(answers[k] ?? payload[k])
  const invalid = plan.min_relevant_postings > plan.target_postings
  return (
    <form
      className="panel review"
      onSubmit={(e) => {
        e.preventDefault()
        if (!disabled && !invalid) respond({ approved: true, ...(editing ? { edited_plan: plan } : {}) })
      }}
    >
      <h2>Review search plan</h2>
      <PlanDetails plan={payload} />
      {editing && (
        <>
          <div className="fields">
            {keys.map((k) => (
              <label key={k}>
                {pretty(k)}
                <input
                  type="number"
                  min="1"
                  required
                  max={pending.limits[k === "max_age_days" ? k : "max_postings_per_run"]}
                  value={answers[k] ?? payload[k]}
                  onChange={(e) => set({ ...answers, [k]: e.target.value })}
                />
              </label>
            ))}
          </div>
          <p>
            {invalid
              ? "Minimum relevant postings cannot exceed the target."
              : "Larger targets or broader publication windows may increase collection time and quota use."}
          </p>
        </>
      )}
      <div className="row wrap">
        <Button className="primary" disabled={disabled || invalid}>
          <Check size={17} />
          {editing ? "Approve changes" : "Approve plan"}
        </Button>
        {!!keys.length && (
          <Button type="button" disabled={disabled} onClick={() => edit(!editing)}>
            <Pencil size={15} />
            {editing ? "Discard edits" : "Edit plan"}
          </Button>
        )}
        <Button type="button" disabled={disabled} onClick={() => respond({ approved: false })}>
          Reject plan
        </Button>
      </div>
    </form>
  )
}
