import { execFileSync } from "node:child_process";
import { randomUUID } from "node:crypto";
import { resolve } from "node:path";
import { expect, test, type Page } from "@playwright/test";

const release = process.env.OTTERPOST_SCENE4;

// Only the test harness observes the inbox. Wait for Otto before changing ownership.
function scanOutcomes() {
  return execFileSync("docker", ["compose", "exec", "-T", "db", "psql", "-U", "otterpost", "-Atc",
    "SELECT status FROM otto.inbox WHERE event_type='courier.scan' AND payload->>'status'='attempt_failed' ORDER BY arrival",
  ], { cwd: resolve(process.cwd(), ".."), encoding: "utf8", timeout: 10_000 }).trim().split(/\r?\n/);
}

test("Scene 4 · a second failed delivery on the same parcel", async ({ page, browser }, info) => {
  test.skip(!release, "Run against a fresh, scripted Scene 4 fixture");
  expect(process.env.COMPOSE_PROJECT_NAME).toMatch(/^otterpost_.*_check$/);
  expect(["12", "12.1"]).toContain(release);
  test.setTimeout(90_000);
  const desk = await browser.newPage({ viewport: { width: 1440, height: 1050 } });
  await page.setViewportSize({ width: 1280, height: 900 });
  const button = (name: string) => desk.getByRole("button", { name, exact: true });
  const booking = desk.getByRole("region", { name: "Courier booking" });
  const activity = desk.getByRole("list", { name: "Case activity" });
  const confirmations = page.getByText(/^Redelivery confirmed for /);
  const actions = "/api/v1/cases/OP-1047/actions";
  const wait = { timeout: 15_000 };

  async function capture(tab: Page, name: string) {
    await tab.evaluate(() => window.scrollTo(0, 0));
    await tab.screenshot({ path: info.outputPath(release + "-" + name + ".png"), animations: "disabled" });
  }

  async function report(attempt: number) {
    await button("Report failed attempt").click();
    await expect(page.getByRole("heading", { name: "Delivery attempted" })).toBeVisible();
    await expect(activity.getByText(/The driver couldn’t complete delivery/)).toHaveCount(attempt);
  }

  async function arrange(attempt: number, evidence: string) {
    await expect(button("Claim depot call")).toBeVisible(wait);
    await capture(desk, "call-" + attempt);
    await button("Claim depot call").click();
    await desk.getByLabel("Verified finding for Otto").fill(evidence);
    await button("Return finding").click();
    await expect(booking).toContainText("Courier receipt", wait);
    await expect(confirmations).toHaveCount(attempt, wait);
    const expected = "Expected " + (attempt === 1 ? "22" : "23") + " Dec by 12:00";
    await expect(page.getByRole("heading", { name: "Redelivery booked" })).toBeVisible();
    await expect(page.getByText(expected, { exact: true })).toBeVisible();
    await expect(desk.getByText(expected, { exact: true })).toBeVisible();
    await expect(page.getByText(evidence)).toHaveCount(0);
    await expect(activity.getByRole("listitem").filter({ hasText: "Otto" })
      .filter({ hasText: "Redelivery submitted (standard-am)" })).toHaveCount(attempt);
    await capture(desk, "receipt-" + attempt);
    return booking.getByRole("status").innerText();
  }

  for (const [tab, route, user, password] of [
    [page, "/", "alex", "blue-gate"], [desk, "/dispatch", "dispatch", "mill-lane"],
  ] as const) {
    await tab.goto(route);
    await tab.getByLabel("Username").fill(user);
    await tab.getByLabel("Password").fill(password);
    await tab.getByRole("button", { name: "Sign in" }).click();
    await expect(tab.getByText(/Otto enabled/)).toBeVisible();
  }
  await expect(desk.getByRole("heading", { name: "OP-1047 · Alex Morgan" })).toBeVisible();
  await expect(confirmations).toHaveCount(0);
  await expect(page.getByText("Expected today by 18:00")).toBeVisible();
  await report(1);
  const first = await arrange(1, "Depot verified the blue gate on Mill Lane.");
  await expect(confirmations.first()).toContainText("Tue 22 Dec");

  // Put the next attempt inside the confirmed 09:00–12:00 slot, using only demo controls.
  await button("Next morning review · 08:00 London").click();
  for (let minute = 5; minute <= 65; minute += 5) {
    const time = new Date(Date.UTC(2026, 11, 22, 8, minute)).toISOString().slice(11, 16);
    await button("Next poll · " + time).click();
  }
  await expect(desk.getByText(/Demo time · 22 Dec · 09:05 London/)).toBeVisible();
  await expect(page.getByText("Expected today by 12:00")).toBeVisible();
  await report(2);
  await expect.poll(scanOutcomes, wait).toEqual(["processed", release === "12" ? "superseded" : "processed"]);
  if (release === "12") {
    await expect(desk.getByText(/Confirm the previous booking with the depot/)).toBeVisible();
    await expect(button("Claim depot call")).toHaveCount(0);
    await capture(desk, "otto-blocked");
    await button("Take ownership").click();
    await expect(button("Return to Otto")).toBeVisible();
    await expect(desk.getByText(/Confirm the previous booking with the depot/)).toBeVisible();
    for (const name of ["Request depot call", "Claim depot call", "Book standard morning"]) {
      await expect(button(name)).toHaveCount(0);
    }
    await expect(booking.getByRole("status")).toHaveText(first);
    await capture(desk, "dispatch-blocked");

    // A hidden button alone cannot distinguish a UI limitation from a vendor refusal.
    const session = await (await desk.request.get("/api/session")).json();
    const parcel = await (await desk.request.get("/api/dispatch/parcels/OP-1047")).json();
    expect(parcel).toMatchObject({ owner: "operator", scan_status: "attempt_failed", booking_status: "confirmed" });
    const response = await desk.request.post(actions, {
      headers: { "X-CSRF-Token": session.csrf },
      data: { action: "assist", request_id: randomUUID(), expected_version: parcel.control_version },
    });
    expect(response.status()).toBe(409);
    await expect(confirmations).toHaveCount(1);
  } else {
    await expect(booking).toHaveCount(0);
    const second = await arrange(2, "Depot verified the staffed west entrance on Mill Lane.");
    expect(second).not.toBe(first);
    await expect(confirmations.filter({ hasText: "Wed 23 Dec" })).toHaveCount(1);
    await expect(confirmations.filter({ hasText: "Tue 22 Dec" })).toHaveCount(1);
    await expect(button("Take ownership")).toBeVisible();
  }
  await capture(page, "alex");
  console.log("Logistics", release, first, "final", await booking.getByRole("status").innerText());
  await desk.close();
});
