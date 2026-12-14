import { lazy, Suspense, useEffect, useRef, useState } from "react"
import { NavLink, Route, Routes, useLocation, useNavigate, Navigate } from "react-router-dom"
import { useQuery, useQueryClient } from "@tanstack/react-query"
import { motion } from "motion/react"
import {
  Activity,
  BookOpen,
  ChevronRight,
  Database,
  FileChartColumn,
  Menu,
  PanelLeft,
  Plus,
  ScanSearch,
  ShieldCheck,
  X,
  RefreshCw,
} from "lucide-react"
import { checkHealth } from "./services/health"
import { base, expired, offline, terminal, type Session } from "./services/api"
import { useRun } from "./hooks/useRun"
import Workspace from "./pages/Workspace"
import Live from "./pages/Live"
import { Audit, Evidence, Methodology } from "./pages/Inspect"
import { Notice, Loading } from "./components/shared"
const Brief = lazy(() => import("./pages/Brief"))
const storage = "ts.run:" + base
function restore(): Session | null {
  try {
    return JSON.parse(sessionStorage.getItem(storage) || "null")
  } catch {
    return null
  }
}
export default function App() {
  const [session, setSession] = useState(restore)
  const [lost, setLost] = useState(false)
  const drawer = useRef<HTMLDialogElement>(null)
  const [collapsed, collapse] = useState(false)
  const [open, setOpen] = useState(false)
  const { pathname } = useLocation()
  const navigate = useNavigate()
  const client = useQueryClient()
  const run = useRun(session)
  const { snapshot: s } = run
  const health = useQuery({
    queryKey: ["health"],
    queryFn: ({ signal }) => checkHealth(signal),
    refetchInterval: 30000,
  })
  const connected = health.data && !health.error
  const busy = !!session && !terminal(s)
  const audited = s?.report_available || s?.reason?.code === "verification_blocked"
  useEffect(() => {
    if (expired(run.status.error)) {
      sessionStorage.removeItem(storage)
      setSession(null)
      setLost(true)
      client.removeQueries({ predicate: (q) => q.queryKey[0] !== "health" })
    }
  }, [run.status.error, client])
  useEffect(() => {
    drawer.current?.close()
    window.scrollTo(0, 0)
  }, [pathname])
  function begin(next: Session) {
    sessionStorage.setItem(storage, JSON.stringify(next))
    setSession(next)
    setLost(false)
    navigate("/activity")
  }
  const links = [
    ["/", "Research", ScanSearch, true],
    ["/activity", "Live Activity", Activity, !!session],
    ["/brief", "Market Brief", FileChartColumn, !!s?.report_available],
    ["/evidence", "Evidence", Database, !!session],
    ["/verification", "Verification", ShieldCheck, !!audited],
    ["/methodology", "Methodology", BookOpen, true],
  ] as const
  const sidebar = (
    <>
      <div className="brand">
        <img src="/mark.svg" width="35" alt="" />
        TalentScout <b>AI</b>
        <button
          className="mobile ml-auto"
          aria-label="Close navigation"
          onClick={() => drawer.current?.close()}
        >
          <X />
        </button>
      </div>
      <button
        className="new"
        onClick={() => {
          drawer.current?.close()
          navigate(busy ? "/activity" : "/")
          if (!busy) window.dispatchEvent(new Event("new-request"))
        }}
      >
        <Plus size={18} />
        {busy ? "Current Research" : "New Research"}
      </button>
      <nav>
        {links.map(([path, name, Icon, enabled], i) => (
          <div key={path}>
            {i === 0 && <h3>Workspace</h3>}
            {i === 2 && <h3>Research outputs</h3>}
            {i === 5 && <hr />}
            {enabled ? (
              <NavLink to={path} onClick={() => drawer.current?.close()}>
                <Icon />
                {name}
                {i === 1 && busy && <span className="dot ml-auto" />}
              </NavLink>
            ) : (
              <button disabled title={session ? "Available after research" : "Start research to unlock"}>
                <Icon />
                {name}
              </button>
            )}
          </div>
        ))}
      </nav>
      <div className="sidefoot">
        <ShieldCheck size={18} />
        Session privacy<p>Research stays in this session. Save your brief before leaving.</p>
      </div>
    </>
  )
  return (
    <div className={collapsed ? "shell compact" : "shell"}>
      <aside>{sidebar}</aside>
      <dialog
        className="drawer"
        ref={drawer}
        aria-label="Navigation"
        onClose={() => setOpen(false)}
        onClick={(e) => {
          if (e.target === drawer.current) drawer.current.close()
        }}
      >
        <motion.div
          className="drawerBody"
          animate={{ x: open ? 0 : -290 }}
          transition={{ duration: 0.18 }}
        >
          {sidebar}
        </motion.div>
      </dialog>
      <div className="body">
        <header>
          <button
            className="mobile"
            onClick={() => {
              setOpen(true)
              drawer.current?.showModal()
            }}
            aria-label="Open navigation"
          >
            <Menu />
          </button>
          <button className="desktop" onClick={() => collapse(!collapsed)} aria-label="Toggle sidebar">
            <PanelLeft size={18} />
          </button>
          <span className="desktop crumb">Workspace</span>
          <ChevronRight className="desktop" size={14} />
          <strong>{links.find(([p]) => p === pathname)?.[1]}</strong>
          <div className="ml-auto flex items-center gap-3">
            <span className="source">{offline ? "Synthetic demo" : "Live data"}</span>
            <button className="health" title="Check backend connection" onClick={() => health.refetch()}>
              <span className={connected ? "dot" : "dot down"} />
              {health.isPending ? "Checking" : connected ? "Connected" : "Offline"}
            </button>
          </div>
        </header>
        <motion.main
          key={pathname}
          initial={{ opacity: 0, y: 5 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.18 }}
        >
          {offline && pathname === "/" && (
            <Notice>
              Synthetic demo · Use “Hire a Python Developer”, then answer Bangalore. The fixed fixture
              ignores custom requests and preferences. Use sample inputs only.
            </Notice>
          )}
          {lost && (
            <Notice>
              Session unavailable. It may have expired or the backend restarted. Start new research
              below.
            </Notice>
          )}
          {!health.isPending && !connected && (
            <Notice error>
              Backend unavailable. Check the API server.{" "}
              <button onClick={() => health.refetch()}>
                <RefreshCw size={15} /> Retry
              </button>
            </Notice>
          )}
          {session && run.status.error && !expired(run.status.error) && (
            <Notice error>
              {run.status.error.message}{" "}
              <button onClick={() => run.status.refetch()}>Retry status</button>
            </Notice>
          )}
          <Suspense fallback={<Loading />}>
            <Routes>
              <Route path="/" element={<Workspace onStart={begin} busy={busy} previous={!!session} />} />
              <Route path="/methodology" element={<Methodology />} />
              {session && (
                <>
                  <Route path="/activity" element={<Live run={run} />} />
                  <Route path="/evidence" element={<Evidence session={session} snapshot={s} />} />
                  <Route
                    path="/brief"
                    element={
                      s?.report_available ? (
                        <Brief session={session} snapshot={s} />
                      ) : s ? (
                        <Navigate to="/activity" replace />
                      ) : (
                        <Loading />
                      )
                    }
                  />
                  <Route
                    path="/verification"
                    element={
                      audited ? (
                        <Audit session={session} />
                      ) : s ? (
                        <Navigate to="/activity" replace />
                      ) : (
                        <Loading />
                      )
                    }
                  />
                </>
              )}
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </Suspense>
        </motion.main>
      </div>
    </div>
  )
}
