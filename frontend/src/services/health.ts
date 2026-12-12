const baseUrl = (import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000").replace(/\/+$/, "")

export async function checkHealth(signal: AbortSignal): Promise<boolean> {
  const response = await fetch(`${baseUrl}/api/health`, {
    cache: "no-store",
    signal: AbortSignal.any([signal, AbortSignal.timeout(5000)]),
  })
  return response.ok && (await response.json())?.status === "ok"
}
