import { test, expect, type Page } from "@playwright/test"
import { execFileSync } from "node:child_process"
import { resolve } from "node:path"

async function recover(page: Page, values: Record<string, unknown>) {
  await page.addInitScript(() =>
    sessionStorage.setItem(
      "ts.run:http://127.0.0.1:8013",
      JSON.stringify({ run_id: "fixture", capability: "test-only" }),
    ),
  )
  await page.route("**/api/v1/runs/fixture", (r) =>
    r.fulfill({
      json: {
        run_id: "fixture",
        elapsed_seconds: 4,
        latest_sequence: 1,
        stage: "failed",
        status: "failed",
        ...values,
      },
    }),
  )
  await page.route("**/api/v1/runs/fixture/events", (r) =>
    r.fulfill({ contentType: "text/event-stream", body: "" }),
  )
}
test("audited synthetic salary plot, confidence, skill filters and print view", async ({ page }) => {
  const backend = resolve("../backend")
  const python = resolve(
    backend,
    process.platform === "win32" ? ".venv/Scripts/python.exe" : ".venv/bin/python",
  )
  const body = execFileSync(
    python,
    [
      "-X",
      "utf8",
      "-c",
      "from scripts.test_agent import synthetic_run; " +
        "state = synthetic_run(12, demo_pay=True, reports_enabled=True, report_llm=False); " +
        "print(state['report_exports']['json'])",
    ],
    { cwd: backend, encoding: "utf8", maxBuffer: 8000000, timeout: 45000 },
  )
  const brief = JSON.parse(body)
  expect(brief.verification.publication_eligible).toBe(true)
  await recover(page, {
    status: "completed",
    report_available: true,
    updated_at: brief.run_notes.reference_time,
  })
  await page.route("**/fixture/report", (r) => r.fulfill({ body, contentType: "application/json" }))
  await page.goto("/brief")
  const pay = page.locator("#Compensation")
  await expect(pay.getByRole("img")).toBeVisible()
  const { minimum, maximum, percentile_25, percentile_75 } = brief.compensation
  const width = Number(await pay.locator("svg rect").getAttribute("width"))
  expect(width).toBeCloseTo((580 * (percentile_75 - percentile_25)) / (maximum - minimum))
  await pay.locator(".confidence summary").click()
  await expect(pay.getByText(/Evidence coverage/)).toBeVisible()
  await page.getByLabel("Skill requirement").selectOption("preferred")
  await expect(page.locator("#Skills")).toContainText("Docker")
  await page.setViewportSize({ width: 390, height: 844 })
  await expect(pay.getByRole("img")).toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390)
  await page.emulateMedia({ media: "print" })
  await expect(page.locator("header")).toBeHidden()
  await expect(page.getByText("Executive summary")).toBeVisible()
  await expect(page.getByRole("button", { name: "Print" })).toHaveCount(0)
})

test("blocked verification exposes diagnostics without fetching a report", async ({ page }) => {
  let attempted = false
  await recover(page, { reason: { code: "verification_blocked", message: "Critical checks failed." } })
  await page.route("**/fixture/report", (r) => {
    attempted = true
    return r.abort()
  })
  await page.route("**/fixture/verification", (r) =>
    r.fulfill({ json: { status: "failed", critical_count: 1, publication_eligible: false } }),
  )
  await page.goto("/brief")
  await expect(page.getByRole("alert")).toContainText("Critical checks failed")
  await page.getByText("Review audit").click()
  await expect(page.getByRole("alert")).toContainText("Publication blocked")
  await expect(page.getByRole("button", { name: "Markdown" })).toHaveCount(0)
  expect(attempted).toBe(false)
})
test("report gate rejects inconsistent critical issues", async ({ page }) => {
  await recover(page, { status: "completed", report_available: true })
  await page.route("**/fixture/report", (r) =>
    r.fulfill({
      json: { verification: { status: "verified", publication_eligible: true, critical_count: 1 } },
    }),
  )
  await page.goto("/brief")
  await expect(page.getByRole("alert")).toContainText("Publication blocked")
  await expect(page.getByRole("button", { name: "JSON" })).toHaveCount(0)
})
test("reset recovers snapshot sequence and keeps the same session", async ({ page }) => {
  await recover(page, { status: "running", stage: "intake", latest_sequence: 22 })
  const cursors: string[] = []
  await page.route("**/fixture/events", (r) => {
    cursors.push(r.request().headers()["last-event-id"])
    return r.fulfill({
      contentType: "text/event-stream",
      body:
        cursors.length === 1
          ? 'event: reset\ndata: {"snapshot_required":true}\n\n'
          : 'id: 23\ndata: {"run_id":"fixture","sequence_number":23,"event_type":"run_completed","message":"Finished."}\n\n',
    })
  })
  await page.goto("/activity")
  await expect(page.getByText("Finished.", { exact: true })).toBeVisible()
  expect(cursors).toEqual(["0", "22"])
})
test("loading recovers to terminal quota error", async ({ page }) => {
  await recover(page, { reason: { code: "rate_limit", message: "Quota exceeded" } })
  let resolve!: () => void
  const wait = new Promise<void>((r) => (resolve = r))
  await page.route("**/api/v1/runs/fixture", async (r) => {
    await wait
    await r.fallback()
  })
  await page.goto("/activity")
  await expect(page.getByText("Loading research…")).toBeVisible()
  resolve()
  await expect(page.getByRole("alert")).toContainText("Provider quota exhausted")
  const badge = page.locator('.badge[data-status="failed"]')
  await expect(badge).toHaveText("Failed")
  await expect(badge).toHaveCSS("color", "rgb(173, 37, 65)")
  await expect(page.getByText("Loading research…")).toHaveCount(0)
})
