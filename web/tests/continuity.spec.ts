import { execFileSync } from "node:child_process";
import { resolve } from "node:path";
import { expect, test } from "@playwright/test";

test("Dispatch corrects an instruction and continues in the same tab while Otto is offline", async ({ page, browser }) => {
  test.skip(process.env.OTTERPOST_E2E !== "1" || !/^otterpost_\w+_check$/.test(process.env.COMPOSE_PROJECT_NAME ?? ""),
    "Stops only the worker in a disposable integration project");
  test.setTimeout(90000);
  const compose = (...args: string[]) => execFileSync("docker", ["compose", ...args], {
    cwd: resolve(process.cwd(), ".."), timeout: 45000,
  });
  const desk = await browser.newPage({ viewport: { width: 1280, height: 900 } });
  for (const [tab, route, name, password] of [
    [page, "/", "alex", "blue-gate"], [desk, "/dispatch", "dispatch", "mill-lane"],
  ] as const) {
    await tab.goto(route);
    await tab.getByLabel("Username").fill(name);
    await tab.getByLabel("Password").fill(password);
    await tab.getByRole("button", { name: "Sign in" }).click();
    await expect(tab.getByText(/Otto enabled/)).toBeVisible();
  }
  const panel = desk.getByRole("region", { name: "Internal notes" });
  await panel.getByLabel("Note applies to").selectOption("delivery");
  await panel.getByLabel("Internal instruction").fill("Mill Lane gate 3");
  await panel.getByLabel("Verified with depot").check();
  await panel.getByRole("button", { name: "Share note" }).click();
  await panel.getByRole("button", { name: "Correct note" }).click();
  await panel.getByLabel("Internal instruction").fill("Mill Lane gate 4");
  await panel.getByLabel("Verified with depot").check();
  await panel.getByRole("button", { name: "Save correction" }).click();
  await expect(panel.getByText("Mill Lane gate 4")).toBeVisible();
  await expect(panel.getByText("Mill Lane gate 3")).toHaveCount(0);
  await desk.getByLabel("Private note", { exact: true }).fill("Call supervisor first");
  await desk.getByRole("button", { name: "Save private note" }).click();
  await expect(desk.getByRole("list", { name: "Case activity" }).getByText("Call supervisor first")).toBeVisible();
  const offline = desk.getByText(/Otto is offline/);
  try {
    compose("stop", "otto");
    await expect(offline).toBeVisible({ timeout: 15000 });
    await desk.getByRole("button", { name: "Take ownership", exact: true }).click();
    await desk.getByLabel("Customer reply").fill("I will call the depot.");
    await desk.getByRole("button", { name: "Send as Dispatch" }).click();
    await expect(page.getByText("I will call the depot.")).toBeVisible();
  } finally {
    compose("up", "-d", "--no-deps", "--wait", "otto");
  }
  await expect(offline).toHaveCount(0, { timeout: 15000 });
  await expect(desk.getByRole("button", { name: "Return to Otto" })).toBeVisible();
  await expect(page.getByText(/Mill Lane gate|Call supervisor first/)).toHaveCount(0);
  await expect(page.getByText("I will call the depot.")).toHaveCount(1);
  await desk.close();
});
