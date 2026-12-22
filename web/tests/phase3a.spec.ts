import { expect, test } from "@playwright/test";

test("Dispatch returns one verified finding and keeps a superseded call private", async ({ page, browser }) => {
  test.skip(process.env.OTTERPOST_PHASE3A !== "1", "Requires a fresh integrated fixture with scripted Otto");
  test.setTimeout(60000);
  const desk = await browser.newPage({ viewport: { width: 1280, height: 900 } });
  for (const [tab, route, user, password] of [
    [page, "/", "sam", "river-bank"], [desk, "/dispatch", "dispatch", "mill-lane"],
  ] as const) {
    await tab.goto(route);
    await tab.getByLabel("Username").fill(user);
    await tab.getByLabel("Password").fill(password);
    await tab.getByRole("button", { name: "Sign in" }).click();
    await expect(tab.getByText(/Otto enabled/)).toBeVisible();
  }
  const button = (name: string) => desk.getByRole("button", { name, exact: true });
  const activity = desk.getByRole("list", { name: "Case activity" });
  const call = desk.getByRole("region", { name: "Depot call", exact: true });
  const finding = desk.getByLabel("Verified finding for Otto");
  const parcels = page.getByLabel("Parcel", { exact: true });
  const reason = "Shift change. Check the latest depot report.";

  await parcels.selectOption("OP-1052");
  await desk.getByRole("button", { name: /OP-1052/ }).click();
  await button("Take ownership").click();
  await desk.getByLabel("Handback reason").fill("   ");
  await expect(button("Return to Otto")).toBeDisabled();
  await desk.getByLabel("Handback reason").fill(reason);
  await button("Return to Otto").click();
  await button("Private only").click();
  await expect(activity.getByText(reason)).toBeVisible();
  const review = /No action due\.|Tracking needs refreshing\./;
  await expect(activity.getByText(review)).toBeVisible({ timeout: 15000 });
  await expect(page.getByText(review)).toHaveCount(0);
  await expect(activity.getByText("Your parcel has left the depot.")).toHaveCount(0);
  await button("Private only").click();
  await expect(activity.getByText("Your parcel has left the depot.")).toBeVisible();

  await button("Report failed attempt").click();
  await expect(call).toBeVisible({ timeout: 15000 });
  await expect(call.getByText("Due in 30 min")).toBeVisible();
  await expect(call.getByRole("definition")).toHaveCount(3);
  for (const item of await call.getByRole("definition").all()) await expect(item).not.toBeEmpty();
  await button("Claim depot call").click();
  await expect(button("Return finding")).toBeDisabled();
  await desk.evaluate(() => window.scrollTo(0, 0));
  await desk.screenshot({ path: "test-results/phase3a-dispatch.png", fullPage: true });
  await desk.setViewportSize({ width: 390, height: 844 });
  expect(await desk.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
  await desk.screenshot({ path: "test-results/phase3a-mobile.png", fullPage: true });
  const access = "Depot verified the east entrance with the concierge.";
  await finding.fill(access);
  await button("Return finding").click();
  await expect(desk.getByRole("region", { name: "Courier booking" })).toContainText("Courier receipt", { timeout: 15000 });
  await expect(activity.getByText(access).first()).toBeVisible();
  await expect(page.getByText(/Redelivery confirmed for/)).toHaveCount(1);
  await expect(page.getByText(reason)).toHaveCount(0);
  await expect(page.getByText(access)).toHaveCount(0);

  // A later scan supersedes the second call while the operator is typing.
  await parcels.selectOption("OP-1061");
  await desk.getByRole("button", { name: /OP-1061/ }).click();
  await button("Report failed attempt").click();
  await expect(call).toBeVisible({ timeout: 15000 });
  await button("Claim depot call").click();
  const late = "Depot checked the side gate after the driver left.";
  await finding.fill(late);
  await button("Confirm delivery").click();
  await expect(page.getByRole("heading", { name: "Delivered" })).toBeVisible();
  await expect(button("Return finding")).toHaveCount(0);
  await expect(desk.getByLabel("Late finding")).toHaveValue(late);
  await button("Save to history only").click();
  await expect(desk.getByLabel("Late finding")).toHaveCount(0);
  await button("Private only").click();
  await expect(activity.getByText(late)).toHaveCount(1);
  await expect(desk.getByRole("region", { name: "Courier booking" })).toHaveCount(0);
  await page.reload();
  await parcels.selectOption("OP-1061");
  await expect(page.getByRole("heading", { name: "Delivered" })).toBeVisible();
  await expect(page.getByText(late)).toHaveCount(0);
  await expect(page.getByText(/Redelivery confirmed for/)).toHaveCount(0);
  await desk.close();
});
