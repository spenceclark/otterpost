import { expect, test } from "@playwright/test";

for (const status of [401, 403, 404]) {
  test(`persistent ${status} ends refresh without a reload`, async ({ page }) => {
    await page.route("**/api/session", route => route.fulfill({ json: {
      role: "customer", display_name: "Alex", references: ["OP-1047"], sms_mode: "simulated",
    } }));
    await page.route("**/api/events", route => route.abort());
    let requests = 0;
    await page.route("**/api/me/parcels/*", route => {
      requests++;
      return route.fulfill({ status, json: { detail: "unavailable" } });
    });
    await page.goto("/");
    if (status === 401) await expect(page.getByLabel("Username")).toBeVisible();
    else await expect(page.getByRole("alert")).toContainText(/access|unavailable/);
    await page.waitForTimeout(1200);
    expect(requests).toBe(1);
  });
}

test("structured validation errors stay out of the login form", async ({ page }) => {
  await page.route("**/api/session", route => route.fulfill({ status: 401, json: {} }));
  await page.route("**/api/session/login", route => route.fulfill({
    status: 422, json: { detail: [{ msg: "invalid", input: "private sentinel" }] },
  }));
  await page.goto("/");
  await page.getByLabel("Username").fill("alex");
  await page.getByLabel("Password").fill("wrong");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("alert")).toHaveText("Check the form fields and try again.");
});

test("a customer can still write while Logistics is out of reach", async ({ page }) => {
  await page.route("**/api/session", route => route.fulfill({ json: {
    role: "customer", display_name: "Alex", references: ["OP-1047"], sms_mode: "simulated", csrf: "x",
  } }));
  await page.route("**/api/events", route => route.fulfill({
    contentType: "text/event-stream", body: "id: 1\nevent: snapshot\ndata: {}\n\n",
  }));
  await page.route("**/api/me/parcels/OP-1047", route => route.fulfill({ json: {
    reference: "OP-1047", customer_name: "Alex Morgan", owner: "otto", control_version: 1,
    clock_at: "2026-12-21T20:20:00Z", eta: "2026-12-21T20:00:00Z", scan_at: "2026-12-21T14:00:00Z",
    scan_status: "out_for_delivery", delivered_at: null, unreachable_since: "2026-12-21T20:14:00Z",
    automation_enabled: true, sms_mode: "simulated", sms_contact: null, timeline: [],
    support: { revision: 1, checked_at: "2026-12-21T20:20:00Z", offer: null, follow_ups: [], texts: false, asked: null, answer: null },
  } }));
  let sent = "";
  await page.route("**/api/me/parcels/OP-1047/messages", route => {
    sent = route.request().postDataJSON().body;
    return route.fulfill({ status: 202, json: {} });
  });
  await page.goto("/");
  await expect(page.locator(".outage")).toContainText("tracking here is from 21 Dec · 20:14 London");
  await page.getByLabel("Message for Otto").fill("Are you there?");
  await page.getByRole("button", { name: "Send message" }).click();
  await expect.poll(() => sent).toBe("Are you there?");
});
