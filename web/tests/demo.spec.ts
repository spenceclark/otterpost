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
  await expect(page.getByRole("status")).toHaveText("Message queued for Otto");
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
  await expect(desk.getByText("Clock advanced to 18:20 London.")).toBeVisible();
  await desk.screenshot({ path: "test-results/dispatch.png", fullPage: true });
  await desk.setViewportSize({ width: 390, height: 844 });
  expect(await desk.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
  await desk.close();
  const reopened = await context.newPage();
  await reopened.goto("/");
  await expect(reopened.getByText("The gate is blue.")).toHaveCount(1);
  await expect(reopened.getByText(/Thanks, I’ve received your message/)).toHaveCount(1, { timeout: 10000 });
  await expect(reopened.getByText("Internal reference 82")).toHaveCount(0);
  await expect(reopened.getByRole("heading", { name: "Otto will check at 18:30" })).toBeVisible();
  await expect(reopened.getByText("Clock advanced to 18:20 London.")).toHaveCount(0);
  await reopened.getByRole("button", { name: "Cancel delay text" }).click();
  await expect(reopened.getByRole("heading", { name: "Delay text cancelled" })).toBeVisible();
  await reopened.getByRole("button", { name: "Turn delay text back on" }).click();
  await expect(reopened.getByRole("heading", { name: "Otto will check at 18:30" })).toBeVisible();
});

test("Sam receives a worker reply and the conversation closes on delivery", async ({ page, browser }) => {
  await page.setViewportSize({ width: 1220, height: 840 });
  await page.goto("/");
  await signIn(page, "sam", "river-bank");
  await page.getByLabel("Message for Otto").fill("Any update?");
  await page.getByRole("button", { name: "Send message" }).click();
  await expect(page.getByText(/The latest delivery estimate is 19:00/)).toBeVisible({ timeout: 10000 });
  await expect(page.getByText("Message queued for Otto")).toHaveCount(0);
  await page.getByRole("button", { name: "Text me if it’s late" }).click();
  await expect(page.getByRole("heading", { name: "Otto will check at 19:30" })).toBeVisible();
  await page.screenshot({ path: "test-results/desktop.png", fullPage: true });

  const desk = await browser.newPage();
  await desk.goto("/dispatch");
  await signIn(desk, "dispatch", "mill-lane");
  await desk.getByRole("button", { name: "OP-1052" }).click();
  await desk.getByRole("button", { name: "Deliver at 19:29" }).click();
  await expect(desk.getByText("Delivery confirmed by the driver.")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Delivered" })).toBeVisible();
  await expect(page.getByLabel("Message for Otto")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Text me if it’s late" })).toHaveCount(0);
  await expect(page.getByText("Any update?")).toHaveCount(1);
  await expect(page.getByText("The gate is blue.")).toHaveCount(0);
  await desk.close();
});

test("Dispatch flags one of Sam’s parcels and the open customer page follows the scan", async ({ page, browser }) => {
  const stream = page.waitForResponse(response => response.url().endsWith("/api/events"));
  await page.goto("/");
  await signIn(page, "sam", "river-bank");
  await expect(page.getByLabel("Parcel", { exact: true })).toBeVisible();
  await page.getByLabel("Parcel", { exact: true }).selectOption("OP-1061");
  await expect(page.getByText("The driver has collected your second parcel.")).toBeVisible();
  expect((await stream).headers()["content-type"]).toContain("text/event-stream");
  const desk = await browser.newPage({ viewport: { width: 1280, height: 850 } });
  await desk.goto("/dispatch");
  await signIn(desk, "dispatch", "mill-lane");
  await desk.getByRole("button", { name: /OP-1061/ }).click();
  await desk.getByRole("button", { name: "Report failed attempt" }).click();
  await expect(page.getByRole("heading", { name: "Delivery attempted" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Text me if it’s late" })).toHaveCount(0);
  await desk.getByLabel("Filter cases").selectOption("review");
  await expect(desk.getByRole("button", { name: /OP-1061/ })).toBeVisible();
  await expect(desk.getByRole("button", { name: /OP-1047/ })).toHaveCount(0);
  await expect(desk.getByText("Check entrance with depot").first()).toBeVisible();
  // The scan changes the queue first. Wait for Otto's subsequent case
  // version before advancing the shared clock with a versioned command.
  await expect(desk.getByRole("button", { name: "Claim depot call" })).toBeVisible({ timeout: 15_000 });
  await desk.getByRole("button", { name: /Next morning review/ }).click();
  await expect(desk.getByText("Dispatch needs to check access with the depot.")).toBeVisible({ timeout: 10000 });
  await expect(page.getByText("Morning review")).toHaveCount(0);
  await desk.getByRole("button", { name: "Stage partner delivery" }).click();
  await expect(desk.getByText("Partner proof staged for the next poll.")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Delivery attempted" })).toBeVisible();
  await desk.getByRole("button", { name: /Next poll · 08:05/ }).click();
  await expect(page.getByRole("heading", { name: "Delivered" })).toBeVisible({ timeout: 10000 });
  await expect(page.getByText("Delivery confirmed by the last-mile partner.")).toBeVisible();
  await expect(page.getByText("Partner proof staged for the next poll.")).toHaveCount(0);
  await page.getByLabel("Parcel", { exact: true }).selectOption("OP-1052");
  await expect(page.getByText("Your parcel has left the depot.")).toBeVisible();
  await expect(page.getByText("The driver has collected your second parcel.")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Text me if it’s late" })).toHaveCount(0);
  await desk.close();
});
