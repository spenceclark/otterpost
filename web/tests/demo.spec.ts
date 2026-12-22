import { expect, test, type Page } from "@playwright/test";

async function signIn(page: Page, user: string, password: string) {
  await page.getByLabel("Username").fill(user);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
}

test("Alex requests a text, closes the tab and sees the saved promise", async ({ page, context, browser }) => {
  await page.goto("/");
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
  await page.close();

  const desk = await browser.newPage();
  await desk.setViewportSize({ width: 1280, height: 840 });
  await desk.goto("/dispatch");
  await signIn(desk, "dispatch", "mill-lane");
  await expect(desk.getByText("The gate is blue.")).toBeVisible();
  await desk.getByLabel("Private note").fill("Internal reference 82");
  await desk.getByRole("button", { name: "Save private note" }).click();
  await expect(desk.getByText("Internal reference 82")).toBeVisible();
  await desk.getByLabel("Parcel", { exact: true }).selectOption("OP-1052");
  await expect(desk.getByText("OP-1052 · Sam Patel")).toBeVisible();
  await expect(desk.getByText("The gate is blue.")).toHaveCount(0);
  await desk.getByLabel("Parcel", { exact: true }).selectOption("OP-1047");
  await expect(desk.getByText("Delay text at 18:30 · scheduled")).toBeVisible();
  await desk.getByRole("button", { name: "Advance to 18:20" }).click();
  await expect(desk.getByText("Clock advanced to 18:20.")).toBeVisible();
  await desk.screenshot({ path: "test-results/dispatch.png", fullPage: true });
  await desk.close();
  const reopened = await context.newPage();
  await reopened.goto("/");
  await expect(reopened.getByText("The gate is blue.")).toBeVisible();
  await expect(reopened.getByText("Internal reference 82")).toHaveCount(0);
  await expect(reopened.getByRole("heading", { name: "Otto will check at 18:30" })).toBeVisible();
  await expect(reopened.getByText("Clock advanced to 18:20.")).toHaveCount(0);
  await reopened.getByRole("button", { name: "Cancel delay text" }).click();
  await expect(reopened.getByRole("heading", { name: "Delay text cancelled" })).toBeVisible();
});
