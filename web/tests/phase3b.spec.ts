import { expect, test } from "@playwright/test";

test("Dispatch rates a closed case, reviews the delivery and sees an overdue depot call", async ({ page, browser }) => {
  test.skip(process.env.OTTERPOST_PHASE3B !== "1", "Requires a fresh integrated fixture with scripted Otto");
  test.setTimeout(90000);
  const desk = await browser.newPage({ viewport: { width: 1280, height: 900 } });
  for (const [tab, route, user, password] of [
    [page, "/", "alex", "blue-gate"], [desk, "/dispatch", "dispatch", "mill-lane"],
  ] as const) {
    await tab.goto(route);
    await tab.getByLabel("Username").fill(user);
    await tab.getByLabel("Password").fill(password);
    await tab.getByRole("button", { name: "Sign in" }).click();
    await expect(tab.getByText(/Otto enabled/)).toBeVisible({ timeout: 15000 });
  }
  const button = (name: string) => desk.getByRole("button", { name, exact: true });
  const activity = desk.getByRole("list", { name: "Case activity" });
  const decision = activity.getByRole("listitem").filter({ hasText: "I’ll check again at 18:30" });
  await page.getByRole("button", { name: "Text me if it’s late" }).click();
  await expect(decision).toBeVisible({ timeout: 15000 });
  await button("Confirm delivery").click();
  await expect(page.getByRole("heading", { name: "Delivered" })).toBeVisible();

  const comment = "Please check the depot scan quality.";
  await decision.getByRole("button", { name: "Rate decision" }).click();
  await expect(button("Save feedback")).toBeDisabled();
  await decision.getByRole("button", { name: "Needs review" }).click();
  await decision.getByLabel("Private comment").fill(comment);
  await button("Save feedback").click();
  await expect(decision.getByText("Rated needs review")).toBeVisible();
  await expect(activity.getByText(comment, { exact: false })).toHaveCount(1);
  await desk.reload();
  await expect(decision.getByText("Rated needs review")).toBeVisible();
  await expect(decision.getByRole("button", { name: "Rate decision" })).toHaveCount(0);
  const replay = decision.getByRole("link", { name: "Download synthetic replay" });
  const data = await replay.getAttribute("href");
  expect(JSON.parse(decodeURIComponent(data!.split(",")[1]))).toEqual({schema: 1, decision: "schedule"});
  await expect(page.getByText("Download synthetic replay")).toHaveCount(0);

  const reason = "Concierge reports the photo is for another block.";
  await desk.getByText("Reopen disputed delivery", { exact: true }).click();
  await desk.getByLabel("Private reason for reopening").fill("   ");
  await expect(button("Open review")).toBeDisabled();
  await desk.getByLabel("Private reason for reopening").fill(reason);
  await button("Open review").click();
  await expect(page.getByRole("heading", { name: "Delivery under review" })).toBeVisible();
  await expect(page.getByText(/The courier marked this parcel as delivered/)).toBeVisible();
  await expect(page.getByText("Delivery confirmed by the driver.")).toHaveCount(1);
  await expect(page.getByRole("button", { name: /delay text|Text me|SMS/ })).toHaveCount(0);
  await expect(button("Return to Otto")).toHaveCount(0);
  await expect(activity.getByText(reason, { exact: false })).toHaveCount(1);
  await expect(desk.getByLabel("Customer reply")).toHaveValue("");

  const message = "Could the driver check the lobby?";
  const response = "We’ve asked the driver to check with reception.";
  await page.getByLabel("Message for Dispatch").fill(message);
  await page.getByRole("button", { name: "Send message" }).click();
  await expect(activity.getByText(message)).toBeVisible();
  await desk.getByLabel("Customer reply").fill(response);
  await button("Send as Dispatch").click();
  await expect(page.getByText(response)).toBeVisible();
  await expect(desk.getByLabel("Customer reply")).toHaveValue("");
  await desk.evaluate(() => window.scrollTo(0, 0));
  await desk.screenshot({ path: "test-results/phase3b-dispatch.png", fullPage: true });
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
  await page.screenshot({ path: "test-results/phase3b-customer.png", fullPage: true });

  const resolution = "Reception confirmed the handoff by phone.";
  await desk.getByText("Resolve dispute", { exact: true }).click();
  await expect(button("Close review")).toBeDisabled();
  await desk.getByLabel("Private resolution").fill(resolution);
  await button("Close review").click();
  await expect(page.getByRole("heading", { name: "Delivery review closed" })).toBeVisible();
  await page.reload();
  await expect(page.getByText(response)).toHaveCount(1);
  await expect(page.getByLabel("Message for Dispatch")).toHaveCount(0);
  for (const text of [comment, reason, resolution, "Rated needs review"]) {
    await expect(page.getByText(text, { exact: false })).toHaveCount(0);
  }

  await desk.getByRole("button", { name: /OP-1052/ }).click();
  await button("Report failed attempt").click();
  await expect(button("Claim depot call")).toBeVisible({ timeout: 15000 });
  await button("Claim depot call").click();
  await expect(desk.getByLabel("Verified finding for Otto")).toBeVisible();
  await button("Advance 31 min · escalate depot call").click();
  const task = desk.getByRole("region", { name: "Depot call", exact: true });
  await expect(task.getByRole("status")).toContainText("Escalated to Dispatch");
  await expect(task.getByText(/^claimed$/i)).toBeVisible();
  await expect(button("Return finding")).toBeDisabled();
  await desk.getByLabel("Filter cases").selectOption("overdue");
  await expect(desk.getByRole("button", { name: /OP-1052/ })).toBeVisible();
  await expect(desk.getByRole("button", { name: /OP-1047/ })).toHaveCount(0);
  await desk.setViewportSize({ width: 390, height: 844 });
  await button("Rate decision").click();
  await button("Helpful").click();
  await button("Save feedback").click();
  await expect(activity.getByText("Rated helpful")).toBeVisible();
  expect(await desk.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
  await desk.screenshot({ path: "test-results/phase3b-mobile.png", fullPage: true });
  await desk.close();
});
