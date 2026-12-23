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
