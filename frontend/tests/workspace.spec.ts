import { test, expect, type Page } from "@playwright/test"
import { readFile } from "node:fs/promises"
import type { components } from "../src/schema"
const api = "**/api/v1/runs"
const button = (page: Page, name: string) => page.getByRole("button", { name })
const widths = [1440, 1024, 768, 390]
async function inspect(page: Page, name: string) {
  await page.evaluate(() => document.fonts.ready)
  for (const width of widths) {
    await page.setViewportSize({ width, height: width === 390 ? 844 : 960 })
    await page.waitForTimeout(280)
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
      name + " " + width,
    ).toBeLessThanOrEqual(width)
    if (process.env.CAPTURE && (width === 1440 || width === 390))
      await page.screenshot({
        path: "../docs/screenshots/" + name + "-" + width + ".png",
        fullPage: true,
        animations: "disabled",
      })
  }
  await page.setViewportSize({ width: 1440, height: 960 })
}
async function start(page: Page) {
  await page.goto("/")
  await page.locator("textarea").fill("Hire a Python Developer")
  await button(page, "Start Research").click()
}
test("offline browser research, refresh, approval, charts, evidence, audit and downloads", async ({
  page,
}) => {
  test.setTimeout(150000)
  const errors: string[] = []
  page.on("pageerror", (e) => errors.push(e.message))
  page.on("console", (message) => {
    if (message.type() === "error") {
      const endpoint = message.location().url.split("?")[0].split("/").at(-1)
      errors.push(endpoint + " · " + message.text())
    }
  })
  const runIds = new Set<string>()
  page.on("request", (request) => {
    const id = new URL(request.url()).pathname.match(/^\/api\/v1\/runs\/([^/]+)/)?.[1]
    if (id) runIds.add(id)
  })
  await page.goto("/")
  await expect(button(page, "Connected")).toBeVisible()
  await inspect(page, "workspace")
  await start(page)
  await expect(page.getByText(/Clarify your request/)).toBeVisible()
  await inspect(page, "clarification")
  await page.reload()
  await expect(button(page, "Submit answers")).toBeDisabled()
  await page.locator(".review input").first().fill("Bangalore")
  await button(page, "Submit answers").click()
  await expect(button(page, "Approve plan")).toBeVisible()
  await inspect(page, "plan")
  await button(page, "Edit plan").click()
  await page.getByLabel("Min relevant postings").fill("4")
  await button(page, "Approve changes").click()
  await expect(page.getByText("Verified brief ready.", { exact: false })).toBeVisible()
  await page.locator("summary").filter({ hasText: "Execution inspector" }).click()
  await expect(page.locator(".events").getByText("run_completed", { exact: true })).toBeVisible()
  await expect(page.locator(".events").getByText("tool_call_started", { exact: true })).toHaveCount(1)
  await inspect(page, "activity")
  const published = page.waitForResponse("**/api/v1/runs/*/report")
  await page.getByText(/Open market brief/).click()
  const report: components["schemas"]["MarketBrief"] = await (await published).json()
  expect(report.verification?.publication_eligible).toBe(true)
  expect(report.compensation).toMatchObject({ median: null })
  expect(JSON.stringify(report)).not.toContain("hidden-secret")
  expect(report.run_notes.clarification_history).toHaveLength(1)
  expect(report.run_notes.approval?.edited_plan?.min_relevant_postings).toBe(4)
  expect(report.run_notes.search_plan.min_relevant_postings).toBe(4)
  await expect(page.getByText("Executive summary")).toBeVisible()
  await expect(page.locator(".kpis section").last().getByText("N/A", { exact: true })).toBeVisible()
  await expect(page.locator(".recharts-surface").first()).toBeVisible()
  await inspect(page, "brief")
  for (const kind of ["JSON", "Markdown"]) {
    const downloaded = page.waitForEvent("download")
    await button(page, kind).click()
    const file = await downloaded
    expect(file.suggestedFilename()).toMatch(/^brief-.*\.(json|md)$/)
    const contents = await readFile(await file.path(), "utf8")
    expect(contents).not.toContain("hidden-secret")
    if (kind === "JSON") expect(JSON.parse(contents)).toEqual(report)
    else {
      expect(contents).toContain(report.run_notes.search_plan.primary_title)
      expect(contents).toContain(`${report.verification?.inspected} inspected`)
      expect(contents).toContain("publication approved")
      expect(contents).toContain("SYNTHETIC ONLY")
    }
  }
  await page
    .getByText(/Inspect evidence/)
    .filter({ visible: true })
    .first()
    .click()
  await expect(page.locator(".records summary").first()).toBeVisible()
  await page.locator(".records summary").first().click()
  const linked = new URL(page.url()).searchParams.getAll("id")
  const record = report.evidence.find((row) => linked.includes(row.evidence_id))
  expect(record?.supporting_posting_ids.length).toBeGreaterThan(0)
  await expect(page.locator(".records")).toContainText(record!.supporting_posting_ids[0])
  await inspect(page, "evidence")
  await button(page, "Clear").click()
  await page.getByLabel("Dimension").selectOption("demand")
  await expect(page.locator(".records summary").first()).toContainText("demand.")
  await page.getByLabel("Search evidence").fill("nonexistent-record")
  await expect(page.getByText("No matching evidence available.")).toBeVisible()
  await page.getByRole("link", { name: "Verification" }).click()
  await expect(page.getByText(/Publication approved/)).toBeVisible()
  await page.locator(".records summary").first().click()
  await inspect(page, "audit")
  await page.getByRole("combobox", { name: "Status", exact: true }).selectOption("passed")
  await expect(page.locator(".records summary").first()).toContainText("Passed")
  expect(runIds.size).toBe(1)
  expect(errors).toEqual([])
})
test("validation, example, duplicate prevention, retry identity and safe API error", async ({
  page,
}) => {
  const keys: string[] = []
  await page.route(api, async (r) => {
    keys.push(r.request().headers()["idempotency-key"])
    await new Promise((resolve) => setTimeout(resolve, 500))
    await r.fulfill({ status: 429, json: { message: "Capacity reached", code: "capacity" } })
  })
  await page.goto("/")
  await button(page, "Start Research").click()
  await expect(page.getByRole("alert")).toContainText("Describe")
  await button(page, "Engineer Texas").click()
  await expect(page.locator("textarea")).toHaveValue("Engineer in Texas")
  expect(keys).toEqual([])
  await button(page, "Start Research").click()
  await expect(button(page, "Starting")).toBeDisabled()
  await expect(page.getByRole("alert")).toContainText("Capacity reached")
  await button(page, "Start Research").click()
  await expect.poll(() => keys.length).toBe(2)
  expect(keys[0]).toBe(keys[1])
})
test("terminal cancellation, no draft exports and expired session recovery", async ({ page }) => {
  await start(page)
  await expect(button(page, "Submit answers")).toBeVisible()
  await button(page, "Cancel research").click()
  await expect(page.getByText("Cancelled", { exact: true }).first()).toBeVisible()
  await page.goto("/brief")
  await expect(page).toHaveURL(/activity/)
  await expect(button(page, "JSON")).toHaveCount(0)
  await page.route("**/api/v1/runs/*", (r) =>
    r.fulfill({ status: 410, json: { code: "expired", message: "Expired" } }),
  )
  await page.reload()
  await expect(page.getByText(/Session unavailable/)).toBeVisible()
  await expect(button(page, "Start Research")).toBeEnabled()
})
test("persistent backend assembly failure blocks publication after real verification", async ({ page }) => {
  const attempted: string[] = []
  await page.route("http://127.0.0.1:8013/**", (route) => {
    const url = new URL(route.request().url())
    if (/\/(report|export)\b/.test(url.pathname)) attempted.push(url.pathname)
    url.port = "8014"
    return route.continue({ url: url.href })
  })
  await start(page)
  await page.locator(".review input").first().fill("Bangalore")
  await button(page, "Submit answers").click()
  await button(page, "Approve plan").click()
  const audit = page.waitForResponse("**/api/v1/runs/*/verification")
  await page.getByText("Review audit").click()
  const result = await (await audit).json()
  expect(result.correction_attempt_count).toBe(1)
  expect(result.history).toHaveLength(2)
  expect(result.publication_eligible).toBe(false)
  await expect(page.getByRole("alert")).toContainText("Publication blocked")
  await expect(button(page, "Markdown")).toHaveCount(0)
  expect(attempted).toEqual([])
})

test("mobile navigation and backend unavailable", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.route("**/api/health", (r) => r.abort())
  await page.goto("/")
  await expect(page.getByRole("alert")).toContainText("Backend unavailable")
  await button(page, "Open navigation").click()
  await page.getByRole("link", { name: "Methodology", exact: true }).click()
  await expect(page.getByRole("heading", { name: "Research methodology" })).toBeVisible()
})
test("partial chunks, multiline frames, heartbeat and reset", async ({ page }) => {
  await page.goto("/")
  const values = await page.evaluate(async () => {
    const modulePath = "/src/services/stream.ts"
    const { parser } = await import(modulePath)
    const events: unknown[] = []
    const parse = parser((x: unknown) => events.push(x))
    for (const character of ': heartbeat\r\n\r\nid: 1\r\ndata: {"sequence_number":1,\r\ndata: "message":"hello"}\r\n\r\nevent: reset\ndata: {}\n\n')
      parse(character)
    return events
  })
  expect(values).toEqual([{ sequence_number: 1, message: "hello" }, null])
})
test("reconnect uses cursor, drops duplicate delivery and stops at terminal", async ({ page }) => {
  const cursors: string[] = []
  await page.route("**/api/v1/runs/*/events", (r) => {
    cursors.push(r.request().headers()["last-event-id"])
    const id = r.request().url().split("/").at(-2)
    const frame = (n: number) =>
      "id: " +
      n +
      "\ndata: " +
      JSON.stringify({
        run_id: id,
        event_type: n === 2 ? "run_cancelled" : "run_started",
        sequence_number: n,
        message: "event " + n,
      }) +
      "\n\n"
    return r.fulfill({
      contentType: "text/event-stream",
      body: frame(1) + (cursors.length > 1 ? frame(2) : ""),
    })
  })
  await start(page)
  await expect(page.getByText(/Execution inspector · 2 events/)).toBeVisible()
  await page.waitForTimeout(1200)
  expect(cursors).toEqual(["0", "1"])
  await button(page, "Cancel research").click()
})
