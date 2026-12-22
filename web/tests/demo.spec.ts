import { expect, test } from "@playwright/test";

test("Alex requests a text, closes the tab and sees the saved promise", async ({ page, context }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Out for delivery" })).toBeVisible();
  await expect(page.getByAltText("OtterPost")).toHaveJSProperty("complete", true);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
  await page.screenshot({ path: "test-results/parcel.png", fullPage: true });
  await page.getByRole("button", { name: "Text me if it’s late" }).click();
  await expect(page.getByRole("heading", { name: "Otto will check at 18:30" })).toBeVisible();
  await page.close();

  const desk = await context.newPage();
  await desk.setViewportSize({ width: 1280, height: 840 });
  await desk.goto("/dispatch");
  await expect(desk.getByText("Delay text at 18:30 · scheduled")).toBeVisible();
  await desk.getByRole("button", { name: "Advance to 18:20" }).click();
  await expect(desk.getByText("Clock advanced to 18:20.")).toBeVisible();
  await desk.screenshot({ path: "test-results/dispatch.png", fullPage: true });
  await desk.getByRole("link", { name: "My parcel" }).click();
  await expect(desk.getByRole("heading", { name: "Otto will check at 18:30" })).toBeVisible();
  await expect(desk.getByText("Clock advanced to 18:20.")).toHaveCount(0);
  await desk.getByRole("button", { name: "Cancel delay text" }).click();
  await expect(desk.getByRole("heading", { name: "Delay text cancelled" })).toBeVisible();
});
