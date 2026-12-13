import { useEffect, useState } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import {
  act,
  read,
  terminal,
  expired,
  type Model,
  type Session,
  type Snapshot,
  type Entry,
} from "@/services/api"
import { follow } from "@/services/stream"

export function useRun(session: Session | null) {
  const client = useQueryClient()
  const id = session?.run_id
  const key = ["status", id]
  const status = useQuery({
    queryKey: key,
    enabled: !!session,
    queryFn: ({ signal }) => read<"Snapshot">(session!, "", signal),
    refetchInterval: (q) => (expired(q.state.error) ? false : terminal(q.state.data) ? 30000 : 2000),
  })
  const snapshot = status.data
  const [entries, setEntries] = useState<Entry[]>([])
  const [connection, setConnection] = useState("Connecting")
  const pending = useQuery({
    queryKey: ["interrupt", id, snapshot?.latest_sequence],
    enabled: !!snapshot?.pending_interrupt,
    staleTime: Infinity,
    queryFn: ({ signal }) => read<"Pending">(session!, "/interrupt", signal),
  })
  const action = useMutation({
    mutationFn: (input: Model["Resume"] | undefined) => act(session!, input),
    onMutate: () => client.cancelQueries({ queryKey: key }),
    onSuccess: (data) => client.setQueryData(key, data),
    onSettled: async (_, error) => {
      await client.invalidateQueries({ queryKey: key })
      // A successful resume consumes the interrupt. Only retry a still-pending review.
      const latest = client.getQueryData<Snapshot>(key)
      if (error && latest?.pending_interrupt) {
        await client.invalidateQueries({ queryKey: ["interrupt", id, latest.latest_sequence] })
      }
    },
  })
  useEffect(() => {
    setEntries([])
    setConnection("Connecting")
    if (!session) return
    const abort = new AbortController()
    const current = () => client.getQueryData<Snapshot>(["status", id])
    const refresh = async () => {
      await client.invalidateQueries({ queryKey: ["status", id] })
      return current()?.latest_sequence ?? 0
    }
    const timer = setTimeout(
      () =>
        void follow(session, abort.signal, setEntries, setConnection, refresh, () =>
          terminal(current()),
        ),
      0,
    )
    return () => {
      clearTimeout(timer)
      abort.abort()
    }
  }, [session, id, client])
  const last = entries.at(-1)
  useEffect(() => {
    if (last && last.sequence_number > (snapshot?.latest_sequence ?? 0)) {
      const tick = setTimeout(() => void client.invalidateQueries({ queryKey: ["status", id] }), 100)
      return () => clearTimeout(tick)
    }
  }, [id, last, client, snapshot?.latest_sequence])
  return { snapshot, status, entries, connection, pending, action }
}
export type Run = ReturnType<typeof useRun>
