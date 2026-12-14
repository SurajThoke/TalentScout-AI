import type { components } from "../schema"
export type Model = components["schemas"]
export type Session = Pick<Model["Accepted"], "run_id" | "capability">
export type Snapshot = Model["Snapshot"]
export type Entry = Model["PublicExecutionEvent"]
export const base = (import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000").replace(/\/+$/, "")
export const offline =
  import.meta.env.VITE_PUBLIC_DEMO === "true" || /^http:\/\/(127\.0\.0\.1|localhost):8013$/.test(base)
export const terminal = (s?: Snapshot) => !!s && ["completed", "cancelled", "failed"].includes(s.status)
export function eligible(v?: Model["VerificationResult"] | null) {
  return (
    v?.publication_eligible &&
    v.status === "verified" &&
    !v.failed &&
    !v.critical_count &&
    !v.issues?.some((i) => i.blocks_publication || i.severity === "critical") &&
    !v.checks?.some((check) => check.status === "failed")
  )
}
export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
    public code = "",
  ) {
    super(message)
  }
}
export const expired = (e: unknown) => e instanceof ApiError && [401, 403, 404, 410].includes(e.status)
export async function request(
  session: Session | null,
  path: string,
  init: RequestInit = {},
  stream = false,
) {
  const headers = new Headers(init.headers)
  if (session) headers.set("Authorization", "Bearer " + session.capability)
  if (init.body) headers.set("Content-Type", "application/json")
  const url = base + "/api/v1/runs" + (session ? "/" + encodeURIComponent(session.run_id) : "") + path
  const signal = stream
    ? init.signal
    : AbortSignal.any([AbortSignal.timeout(20000), ...(init.signal ? [init.signal] : [])])
  let r: Response
  try {
    r = await fetch(url, { ...init, headers, signal, redirect: "error", cache: "no-store" })
  } catch {
    throw new ApiError(
      0,
      signal?.aborted
        ? "Request timed out. Check your connection and retry."
        : "Backend unavailable. Check your connection and retry.",
    )
  }
  if (!r.ok) {
    const problem: Partial<Model["Problem"]> = await r.json().catch(() => ({}))
    throw new ApiError(r.status, problem.message || "Unable to complete this request.", problem.code)
  }
  return r
}
export async function read<K extends keyof Model>(
  session: Session,
  path: string,
  signal?: AbortSignal,
): Promise<Model[K]> {
  return (await request(session, path, { signal })).json()
}
export async function start(body: Model["Start"], key: string): Promise<Model["Accepted"]> {
  let client = sessionStorage.getItem("ts.client")
  if (!client) {
    client = crypto.randomUUID()
    sessionStorage.setItem("ts.client", client)
  }
  return (
    await request(null, "", {
      method: "POST",
      headers: { "X-Client-Session": client, "Idempotency-Key": key },
      body: JSON.stringify(body),
    })
  ).json()
}
export async function act(session: Session, resume?: Model["Resume"]): Promise<Snapshot> {
  return (
    await request(session, resume ? "/resume" : "/cancel", {
      method: "POST",
      body: JSON.stringify(resume),
    })
  ).json()
}
export async function download(session: Session, kind: "json" | "markdown") {
  const r = await request(session, "/export/" + kind)
  const name = r.headers
    .get("Content-Disposition")
    ?.match(/filename="(brief-[a-zA-Z0-9_-]+\.(json|md))"/)?.[1]
  const a = document.createElement("a")
  a.href = URL.createObjectURL(await r.blob())
  a.download = name || "market_brief." + (kind === "json" ? "json" : "md")
  a.click()
  setTimeout(() => URL.revokeObjectURL(a.href), 1000)
}
