import { test, expect } from "@playwright/test"

test("clear scope skips clarification, reconnects to one run and starts retrieval", async ({
  page,
  context,
}) => {
  let starts = 0
  const streams: string[] = []
  const runs = new Set<string>()
  page.on("request", (request) => {
    const path = new URL(request.url()).pathname
    if (path === "/api/v1/runs" && request.method() === "POST") starts++
    const id = path.match(/^\/api\/v1\/runs\/([^/]+)/)?.[1]
    if (id) runs.add(id)
    if (path.endsWith("/events")) streams.push(request.headers()["last-event-id"])
  })
  await page.goto("/")
  await page.locator("textarea").fill("Hire a Python Developer in Bangalore")
  // The offline interpretation fixture intentionally returns no location.
  await page.getByRole("button", { name: "Preferences" }).click()
  await page.getByLabel("Location", { exact: true }).fill("Bangalore")
  await page.getByRole("button", { name: "Start Research" }).click()
  const approve = page.getByRole("button", { name: "Approve plan" })
  await expect(approve).toBeVisible()
  await expect(page.getByText(/Stream · Connected/)).toBeVisible()
  await context.setOffline(true)
  try {
    await expect(page.getByText(/Stream · Reconnecting/)).toBeVisible({ timeout: 8000 })
  } finally {
    await context.setOffline(false)
  }
  await expect(page.getByText(/Stream · Connected/)).toBeVisible()
  expect(streams.some((cursor) => Number(cursor) > 0)).toBe(true)
  await approve.click()
  await page.getByText(/Execution inspector/).click()
  const log = page.locator(".events")
  await expect(log.getByText("tool_call_started", { exact: true })).toHaveCount(1)
  await expect(log.getByText("run_completed", { exact: true })).toBeVisible()
  await expect(log.getByText("run_started", { exact: true })).toHaveCount(1)
  await expect(log.getByText("clarification_requested", { exact: true })).toHaveCount(0)
  expect(starts).toBe(1)
  expect(runs.size).toBe(1)
  await page.getByText(/Open market brief/).click()
  await expect(page.getByText("Executive summary")).toBeVisible()
  if (process.env.SKILL_CALLS === "1" && process.env.SKILL_BATCH_SIZE === "3") {
    await expect(page.locator("#Skills")).toContainText("50% coverage")
    await expect(page.locator("#Skills")).toContainText("Incomplete coverage")
  }
})

test("keyboard, focus, reduced motion and mobile drawer", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" })
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto("/")
  const open = page.getByRole("button", { name: "Open navigation" })
  await expect(open).toBeVisible()
  await page.keyboard.press("Tab")
  await expect(open).toBeFocused()
  await expect(open).toHaveCSS("outline-style", "solid")
  await page.keyboard.press("Enter")
  await expect(page.getByRole("dialog")).toBeVisible()
  await page.keyboard.press("Escape")
  await expect(open).toBeFocused()
  await expect(open).toHaveCSS("transition-duration", "0s")
  await page.locator("textarea").focus()
  await page.keyboard.type("Python Developer")
  await page.keyboard.press("Tab")
  await expect(page.getByLabel("Seniority").first()).toBeFocused()
  await expect(page.locator("main")).toHaveCSS("transform", "none")
})
