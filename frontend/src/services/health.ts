import { base as baseUrl } from "./api"

export async function checkHealth(signal: AbortSignal): Promise<boolean> {
  const response = await fetch(`${baseUrl}/api/health`, {
    cache: "no-store",
    signal: AbortSignal.any([signal, AbortSignal.timeout(5000)]),
  })
  return response.ok && (await response.json())?.status === "ok"
}
