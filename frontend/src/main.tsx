import { useEffect, useState } from "react"
import { createRoot } from "react-dom/client"
import { Radar, RefreshCw, Server } from "lucide-react"
import { Button } from "@/components/ui/button"
import { checkHealth } from "@/services/health"
import "./index.css"

const colors = {
  Checking: "bg-primary",
  Connected: "bg-intelligence",
  Unreachable: "bg-rose-500",
}

function App() {
  const [status, setStatus] = useState<keyof typeof colors>("Checking")
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    async function refresh() {
      const healthy = await checkHealth(controller.signal).catch(() => false)
      if (!controller.signal.aborted) {
        setStatus(healthy ? "Connected" : "Unreachable")
      }
    }
    void refresh()
    const timer = window.setInterval(refresh, 30000)
    return () => {
      controller.abort()
      window.clearInterval(timer)
    }
  }, [attempt])

  return (
    <main className="grid min-h-dvh place-items-center px-5 py-12">
      <section className="w-full max-w-xl text-center">
        <div className="mx-auto grid size-16 place-items-center rounded-2xl bg-navy shadow-lg">
          <Radar aria-hidden className="size-9 text-intelligence" />
        </div>
        <h1 className="mt-6 text-4xl font-bold tracking-tight sm:text-6xl">
          TalentScout <span className="text-primary">AI</span>
        </h1>
        <p className="mt-4 text-lg text-slate-600">
          Evidence-driven intelligence. Smarter hiring decisions.
        </p>
        <div className="mt-10 flex flex-wrap items-center justify-between gap-5 rounded-2xl border border-slate-200 bg-white p-6 text-left shadow-sm">
          <div className="flex items-center gap-4">
            <Server aria-hidden className="text-secondary" />
            <div>
              <h2 className="font-semibold">Backend connection</h2>
              <p role="status" className="mt-1 flex items-center gap-2 text-sm text-slate-600">
                <span className={`size-2 rounded-full ${colors[status]}`} />
                {status}
              </p>
            </div>
          </div>
          <Button disabled={status === "Checking"} onClick={() => {
            setStatus("Checking")
            setAttempt(value => value + 1)
          }}>
            <RefreshCw aria-hidden size={16} /> Check again
          </Button>
        </div>
      </section>
    </main>
  )
}

createRoot(document.getElementById("root")!).render(<App />)
