import { expect, test, type Page } from "@playwright/test";

async function signIn(page: Page, user: string, password: string) {
  await page.getByLabel("Username").fill(user);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
}

test("Alex requests a text, closes the tab and sees the saved promise", async ({ page, context, browser }) => {
  await page.goto("/");
  await expect(page.getByRole("button", { name: "Sign in" })).toBeVisible();
  await page.screenshot({ path: "test-results/signin.png", fullPage: true });
  await signIn(page, "alex", "blue-gate");
  await expect(page.getByRole("heading", { name: "Out for delivery" })).toBeVisible();
  await expect(page.getByAltText("OtterPost")).toHaveJSProperty("complete", true);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
  await page.screenshot({ path: "test-results/parcel.png", fullPage: true });
  await page.getByRole("button", { name: "Text me if it’s late" }).click();
  await expect(page.getByRole("heading", { name: "Otto will check at 18:30" })).toBeVisible();
  await page.getByLabel("Message for Otto").fill("The gate is blue.");
  await page.getByRole("button", { name: "Send message" }).click();
  await expect(page.getByText("The gate is blue.")).toBeVisible();
  await expect(page.getByLabel("Message for Otto")).toHaveValue("");
  await page.screenshot({ path: "test-results/chat.png", fullPage: true });
  await page.close();

  const desk = await browser.newPage();
  await desk.setViewportSize({ width: 1280, height: 840 });
  await desk.goto("/dispatch");
  await signIn(desk, "dispatch", "mill-lane");
  await expect(desk.getByText("The gate is blue.")).toBeVisible();
  await desk.getByLabel("Private note").fill("Internal reference 82");
  await desk.getByRole("button", { name: "Save private note" }).click();
  await expect(desk.getByText("Internal reference 82")).toBeVisible();
  await desk.getByRole("button", { name: "OP-1052" }).click();
  await expect(desk.getByText("OP-1052 · Sam Patel")).toBeVisible();
  await expect(desk.getByText("The gate is blue.")).toHaveCount(0);
  await desk.getByRole("button", { name: "OP-1047" }).click();
  await expect(desk.getByText("Delay text at 18:30 · scheduled")).toBeVisible();
  await desk.getByRole("button", { name: "Advance to 18:20" }).click();
  await expect(desk.getByText("Clock advanced to 18:20.")).toBeVisible();
  await desk.screenshot({ path: "test-results/dispatch.png", fullPage: true });
  await desk.setViewportSize({ width: 390, height: 844 });
  expect(await desk.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
  await desk.close();
  const reopened = await context.newPage();
  await reopened.goto("/");
  await expect(reopened.getByText("The gate is blue.")).toHaveCount(1);
  await expect(reopened.getByText("Internal reference 82")).toHaveCount(0);
  await expect(reopened.getByRole("heading", { name: "Otto will check at 18:30" })).toBeVisible();
  await expect(reopened.getByText("Clock advanced to 18:20.")).toHaveCount(0);
  await reopened.getByRole("button", { name: "Cancel delay text" }).click();
  await expect(reopened.getByRole("heading", { name: "Delay text cancelled" })).toBeVisible();
  await expect(reopened.getByRole("button", { name: "Turn delay text back on" })).toBeVisible();
});

test("polling moves from a queued message to Otto’s reply and closes on delivery", async ({ page }) => {
  // Keep transition timing independent of the worker's lease and batch intervals.
  let step = 0;
  const now = "2026-12-21T14:00:00Z";
  const timeline = [
    { sequence: 1, occurred_at: now, source: "Sam Patel", body: "Any update?" },
    { sequence: 2, occurred_at: now, source: "Otto", body: "Your parcel is on its way." },
    { sequence: 3, occurred_at: now, source: "Courier", body: "Delivery confirmed by the driver." },
  ];
  let writes = 0;
  await page.route("**/api/me/parcels/**", route => {
    if (route.request().method() !== "GET") {
      writes++;
      return route.abort();
    }
    return route.fulfill({ json: {
      reference: "OP-1052", customer_name: "Sam Patel", control_version: 1, owner: "otto",
      eta: "2026-12-21T19:00:00Z", clock_at: now, delivered_at: step === 2 ? now : null,
      due_at: null, status: null, sms_consent: false, pending_messages: step === 0 ? 1 : 0,
      timeline: timeline.slice(0, step + 1),
    } });
  });
  await page.setViewportSize({ width: 1220, height: 840 });
  await page.goto("/");
  await signIn(page, "sam", "river-bank");
  await expect(page.getByRole("status")).toHaveText("Message queued for Otto");
  step = 1;
  await expect(page.getByText("Your parcel is on its way.")).toBeVisible();
  await expect(page.getByText("Message queued for Otto")).toHaveCount(0);
  await page.screenshot({ path: "test-results/desktop.png", fullPage: true });
  step = 2;
  await expect(page.getByRole("heading", { name: "Delivered" })).toBeVisible();
  await expect(page.getByLabel("Message for Otto")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Text me if it’s late" })).toHaveCount(0);
  await expect(page.getByText("Any update?")).toHaveCount(1);
  expect(writes).toBe(0);
});
