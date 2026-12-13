import { expired, request, type Entry, type Session } from "./api"

export function parser(receive: (row: Entry | null) => void) {
  let buffer = ""
  return (chunk: string) => {
    buffer += chunk
    const frames = buffer.split(/\r?\n\r?\n/)
    buffer = frames.pop()!
    for (const frame of frames) {
      const fields = frame.split(/\r?\n/)
      const data = fields
        .filter((x) => x.startsWith("data:"))
        .map((x) => x.slice(5).replace(/^ /, ""))
        .join("\n")
      if (!data) continue
      if (fields.some((x) => /^event:\s*reset$/.test(x))) {
        receive(null)
        continue
      }
      const row: Entry = JSON.parse(data)
      const id = fields
        .find((x) => x.startsWith("id:"))
        ?.slice(3)
        .trim()
      if (!Number.isSafeInteger(row.sequence_number) || String(row.sequence_number) !== id)
        throw Error("Invalid sequence")
      receive(row)
    }
  }
}
export async function follow(
  session: Session,
  signal: AbortSignal,
  update: (entries: Entry[]) => void,
  connection: (s: string) => void,
  refresh: () => Promise<number>,
  done: () => boolean,
) {
  let cursor = 0,
    delay = 500
  let history: Entry[] = []
  while (!signal.aborted) {
    const controller = new AbortController()
    // A buffered fetch can stay open even after the browser reports a network loss.
    const offline = () => controller.abort()
    window.addEventListener("offline", offline)
    let timer: number | undefined
    const guard = () => {
      clearTimeout(timer)
      timer = window.setTimeout(() => controller.abort(), 130000)
    }
    try {
      guard()
      const response = await request(
        session,
        "/events",
        {
          signal: AbortSignal.any([signal, controller.signal]),
          headers: { "Last-Event-ID": String(cursor) },
        },
        true,
      )
      if (!response.body) throw Error()
      connection("Connected")
      let reset = false,
        finished = false
      const parse = parser((row) => {
        if (!row) {
          reset = true
          return
        }
        if (row.run_id !== session.run_id || row.sequence_number <= cursor) return
        if (row.sequence_number !== cursor + 1) {
          reset = true
          return
        }
        cursor = row.sequence_number
        delay = 500
        history.push(row)
        if (history.length > 1000) history.shift()
        if (["run_cancelled", "run_completed", "run_failed"].includes(row.event_type)) finished = true
      })
      const reader = response.body.pipeThrough(new TextDecoderStream()).getReader()
      while (!signal.aborted) {
        const value = await reader.read()
        if (value.done) break
        guard()
        parse(value.value)
        if (reset) break
        update([...history])
      }
      if (signal.aborted) return
      if (reset) {
        controller.abort()
        const next = await refresh()
        if (signal.aborted) return
        if (next <= cursor) throw Error("Snapshot not yet available")
        cursor = next
        history = []
        update([])
        if (done()) return
        continue
      }
      if (finished || done()) {
        connection("Closed")
        await refresh()
        return
      }
    } catch (e) {
      if (signal.aborted) return
      if (expired(e) || done()) {
        await refresh()
        return
      }
    } finally {
      window.removeEventListener("offline", offline)
      clearTimeout(timer)
      controller.abort()
    }
    connection("Reconnecting")
    await refresh()
    if (done() || signal.aborted) return
    await new Promise<void>((resolve) => {
      const finish = () => {
        clearTimeout(t)
        signal.removeEventListener("abort", finish)
        window.removeEventListener("online", finish)
        resolve()
      }
      const t = setTimeout(finish, delay)
      window.addEventListener("online", finish, { once: true })
      signal.addEventListener("abort", finish, { once: true })
    })
    delay = Math.min(delay * 2, 10000)
  }
}
