import { expect, test } from "@playwright/test";

// Run against a fresh scripted stack. Never submit an action if the backend
// isn't identifying itself as the in-process simulator.
test("phone replies, signed-in parcel selection and account-wide STOP", async ({ page, browser }) => {
  test.skip(process.env.OTTERPOST_PHASE4A !== "1", "Requires a fresh simulated SMS fixture");
  test.setTimeout(90_000);
  const desk = await browser.newPage({ viewport: { width: 1280, height: 900 } });
  const sam = await browser.newPage({ viewport: { width: 390, height: 844 } });
  for (const [tab, route, user, password] of [
    [page, "/", "alex", "blue-gate"], [desk, "/dispatch", "dispatch", "mill-lane"],
    [sam, "/", "sam", "river-bank"],
  ] as const) {
    await tab.goto(route);
    await tab.getByLabel("Username").fill(user);
    await tab.getByLabel("Password").fill(password);
    await tab.getByRole("button", { name: "Sign in" }).click();
    await expect(tab.getByText(/Otto enabled/)).toBeVisible({ timeout: 15_000 });
    await expect(tab.getByText("Simulated SMS", { exact: true })).toBeVisible();
  }

  const phone = page.getByRole("region", { name: "Simulated phone inbox" });
  await expect(phone.locator("summary")).toContainText("Alex’s phone");
  await expect(phone.locator("summary")).toContainText(/•••• \d{4}/);
  await page.getByRole("button", { name: "Text me if it’s late" }).click();
  await expect(desk.getByText("Delay text at 18:30 · scheduled")).toBeVisible({ timeout: 15_000 });
  await sam.getByRole("button", { name: "Text me if it’s late" }).click();
  await expect(sam.getByRole("heading", { name: "Otto will check at 19:30" })).toBeVisible({ timeout: 15_000 });
  await desk.getByRole("button", { name: "Advance to check" }).click();
  await expect(page.getByRole("heading", { name: "Delay text sent" })).toBeVisible({ timeout: 15_000 });
  await expect(page.getByRole("heading", { name: "Out for delivery" })).toBeVisible();
  await expect(desk.getByRole("button", { name: /live SMS/ })).toHaveCount(0);

  const log = page.getByRole("log", { name: "Parcel updates" });
  await expect(log.getByText("OtterPost · Simulated SMS")).toBeVisible();
  const reply = "Can you check the delivery estimate?";
  await phone.getByLabel("Simulated SMS reply").fill(reply);
  await phone.getByRole("button", { name: "Reply by SMS" }).click();
  await expect(phone.getByText(reply)).toHaveCount(1);
  await expect(log.getByText(reply)).toHaveCount(1);
  await expect(log.getByText("You · SMS")).toBeVisible();
  await expect(desk.getByText(reply, { exact: true })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
  await page.screenshot({ path: "test-results/phase4a-phone.png", fullPage: true });
  await desk.screenshot({ path: "test-results/phase4a-dispatch.png", fullPage: true });

  // The parcel visible when Sam sends the SMS must not decide where it lands.
  const samPhone = sam.getByRole("region", { name: "Simulated phone inbox" });
  const samLog = sam.getByRole("log", { name: "Parcel updates" });
  const choose = sam.getByLabel("Parcel", { exact: true });
  const question = "Could you check the other entrance?";
  await expect(choose).toHaveValue("OP-1052");
  await expect(samPhone.locator("summary")).toContainText("Sam’s phone");
  await samPhone.locator("summary").click();
  await samPhone.getByLabel("Simulated SMS reply").fill(question);
  await samPhone.getByRole("button", { name: "Send simulated SMS" }).click();
  await expect(sam.getByRole("heading", { name: "Which parcel is your text about?" })).toBeVisible();
  await expect(samLog.getByText(question)).toHaveCount(0);
  await choose.selectOption("OP-1061");
  const link = sam.getByRole("button", { name: "Link text to OP-1061" });
  await expect(link).toBeVisible();
  await expect(samLog.getByText(question)).toHaveCount(0);
  expect(await sam.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
  await sam.screenshot({ path: "test-results/phase4a-picker.png", fullPage: true });
  await link.click();
  await expect(samLog.getByText(question)).toHaveCount(1);
  await expect(link).toHaveCount(0);
  await expect(log.getByText(question)).toHaveCount(0);

  // Stop on the second parcel, then check the first parcel's outstanding promise.
  await sam.getByRole("button", { name: "Stop texts for all parcels" }).click();
  await sam.getByRole("button", { name: "Stop all texts" }).click();
  const off = sam.getByText("Texts are off for all your parcels.");
  await expect(off).toBeVisible();
  await sam.reload();
  await expect(choose).toHaveValue("OP-1052");
  await expect(off).toBeVisible();
  await expect(sam.getByRole("heading", { name: "Delay text cancelled" })).toBeVisible();
  await expect(sam.getByRole("button", { name: /Turn delay text back on|Text me if/ })).toHaveCount(0);
  await expect(samLog.getByText(question)).toHaveCount(0);
  await sam.close();
  await desk.close();
});

test("Dispatch release and carrier receipts with intercepted API responses", async ({ page }) => {
  test.skip(process.env.OTTERPOST_PHASE4A !== "1", "Phase 4A browser checks");
  await page.setViewportSize({ width: 1280, height: 900 });
  let staff = true;
  let allowed = false;
  let status = "pending";
  const requests: object[] = [];
  // No authenticated session and no backend writes. Keep the event stream
  // pending and drive updates by refreshing the simulated snapshot.
  await page.route("**/api/**", route => {
    const req = route.request();
    const path = new URL(req.url()).pathname;
    if (req.method() !== "GET") {
      requests.push({ path, ...req.postDataJSON() });
      status = "uncertain";
      allowed = false;
      return route.fulfill({ json: {} });
    }
    if (path === "/api/events") return;
    if (path === "/api/session") return route.fulfill({ json: {
      display_name: staff ? "Dispatch" : "Alex", role: staff ? "operator" : "customer",
      references: ["OP-1047"], model_provider: "scripted", sms_mode: "live", csrf: "test",
    } });
    if (path === "/api/dispatch/queue") return route.fulfill({ json: [] });
    if (path.endsWith("/parcels/OP-1047")) return route.fulfill({ json: {
      customer_name: "Alex", reference: "OP-1047", timeline: [], owner: "otto",
      clock_at: "2026-12-01T18:30:00Z", eta: "2026-12-01T18:00:00Z", scan_status: "out_for_delivery",
      automation_enabled: true, sms_mode: "live", sms_contact: "•••• 1047", sms_consent: true, sms_opted_out: false,
      can_release_sms: allowed, generation: 4, control_version: 17, sms_status: status,
      status: status === "pending" ? "queued" : "sent",
    } });
    return route.abort();
  });
  await page.goto("/dispatch");
  await expect(page.getByText("Delay text pending")).toBeVisible();
  await expect(page.getByText("Demo controls")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Replay case events" })).toHaveCount(0);
  const review = page.getByRole("button", { name: "Review live SMS" });
  await expect(review).toHaveCount(0);
  allowed = true;
  await page.reload();
  await review.click();
  await expect(page.getByText(/One real delay text for OP-1047 to •••• 1047/)).toBeVisible();
  await page.getByRole("button", { name: "Go back" }).click();
  await review.click();
  expect(requests).toHaveLength(0);
  await page.getByRole("button", { name: "Send one live SMS" }).click();
  await expect(page.getByText("Text delivery unconfirmed")).toBeVisible();
  await expect(page.getByRole("button", { name: /live SMS/ })).toHaveCount(0);
  await page.reload();
  await expect(page.getByRole("alert")).toContainText("Do not send another text");
  expect(requests).toEqual([{
    path: "/api/v1/cases/OP-1047/actions", request_id: expect.any(String),
    action: "release_sms", expected_version: 17, generation: 4,
  }]);

  staff = false;
  for (const [outcome, title] of [
    ["queued", "Delay text queued by carrier"], ["failed", "Delay text failed"],
    ["sent", "Delay text sent"], ["delivered", "Delay text delivered to phone"],
  ]) {
    status = outcome;
    await page.goto("/");
    await expect(page.getByRole("heading", { name: title })).toBeVisible();
    await expect(page.getByRole("heading", { name: "Out for delivery" })).toBeVisible();
    await expect(page.getByLabel("Simulated SMS reply")).toHaveCount(0);
  }
});
