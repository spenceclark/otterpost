import { expect, test } from "@playwright/test";

test("a dispatcher keeps a conditional promise without Otto or inference", async ({ page, browser }) => {
  test.skip(process.env.OTTERPOST_MANUAL !== "1", "Requires the separate manual-only fixture");
  const desk = await browser.newPage({ viewport: {width: 1280, height: 900} });
  for (const [tab, route, name, password] of [
    [page, "/", "alex", "blue-gate"], [desk, "/dispatch", "dispatch", "mill-lane"],
  ] as const) {
    await tab.goto(route);
    await tab.getByLabel("Username").fill(name);
    await tab.getByLabel("Password").fill(password);
    await tab.getByRole("button", { name: "Sign in" }).click();
    await expect(tab.getByText(/Manual desk/)).toBeVisible({ timeout: 15000 });
  }
  await page.getByLabel("Message for Dispatch").fill("Where is my parcel?");
  await page.getByRole("button", {name: "Send message"}).click();
  await expect(desk.getByText("Where is my parcel?")).toBeVisible();
  await desk.getByLabel("Customer reply").fill("The depot expects delivery by 18:00.");
  await desk.getByRole("button", {name: "Send as Dispatch"}).click();
  await expect(page.getByText("The depot expects delivery by 18:00.")).toBeVisible();
  await page.getByRole("button", {name:"Text me if it’s late"}).click();
  await desk.getByRole("button", {name:"Promise delay text"}).click();
  await expect(page.getByText("Dispatch will check at 18:30")).toBeVisible();
  await desk.getByRole("button", {name:"Advance to check"}).click();
  await expect(desk.getByText("Check due on time.")).toBeVisible();
  await desk.screenshot({path:"test-results/manual.png",fullPage:true});
  await desk.getByRole("button", {name:"Send due delay text"}).click();
  await expect(page.getByText("Delay text sent")).toBeVisible();
  await desk.close();
});
