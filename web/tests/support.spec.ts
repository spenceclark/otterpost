import { expect, test, type Page } from "@playwright/test";

// The scripted model runs the tool calls written in a message. This checks the screens, not Otto.
test.skip(process.env.OTTERPOST_E2E !== "1", "Requires a stack with Otto and the scripted model");

const at = (hhmm: string) => "2026-12-21T" + hhmm;

async function signIn(page: Page, route: string, name: string, password: string) {
  await page.goto(route);
  await page.getByLabel("Username").fill(name);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
}

async function write(page: Page, body: string) {
  await page.getByLabel("Message for Otto").fill(body);
  await page.getByRole("button", { name: "Send message" }).click();
}

test("a customer, Dispatch and a phone share one case with Otto", async ({ page, browser }) => {
  test.setTimeout(90000);
  const errors: string[] = [];
  const desk = await browser.newPage({ viewport: { width: 1280, height: 900 } });
  for (const tab of [page, desk]) tab.on("pageerror", e => errors.push(e.message));
  await signIn(page, "/", "alex", "blue-gate");
  await signIn(desk, "/dispatch", "dispatch", "mill-lane");

  // An offer changes nothing until the customer accepts it.
  await write(page, `Can you let me know? [[offer_follow_up ${JSON.stringify({
    about: "Whether it has arrived", channel: "sms", check_at: at("17:00"), contact_by: at("17:30"),
  })}]]`);
  await expect(page.getByRole("button", { name: "Yes please" })).toBeVisible({ timeout: 20000 });
  await expect(page.getByLabel("Follow-up")).toHaveCount(0);
  await page.getByRole("button", { name: "Yes please" }).click();
  await expect(page.getByLabel("Follow-up")).toContainText("Text by");
  await page.screenshot({ path: "test-results/customer.png", fullPage: true });

  // Dispatch sees the promise, the request and every step Otto took.
  await write(page, `Where is it? [[ask_colleague ${JSON.stringify({
    title: "Where is the van?", details: "The customer wants to know.", answer_from: at("17:10"),
  })}]]`);
  const request = desk.getByLabel("Request", { exact: true });
  await expect(request).toContainText("The customer wants to know.", { timeout: 20000 });
  await expect(request).toContainText("Can’t be known before");
  await expect(page.getByText("Request to Dispatch · waiting for someone to open it")).toBeVisible();
  await desk.getByText("What Otto did").click();
  await expect(desk.getByText("What Otto did")).toHaveCount(1);
  await expect(desk.getByText("ask colleague")).toBeVisible();
  await request.getByRole("button", { name: "Claim request" }).click();
  await expect(page.getByText("Request to Dispatch · someone is working on it")).toBeVisible();
  await page.screenshot({ path: "test-results/asked.png", fullPage: true });
  await request.getByLabel("Source", { exact: true }).fill("Croydon depot");
  await request.getByLabel("Answer for Otto and the customer").fill("The van is on its last road.");
  await request.getByLabel("Private call notes").fill("SENTINEL-9917");
  await request.getByLabel("Confirmed with the source and safe to share").check();
  await desk.screenshot({ path: "test-results/dispatch.png", fullPage: true });
  await request.getByRole("button", { name: "Send answer" }).click();
  await expect(page.getByText("The van is on its last road.")).toBeVisible();
  await expect(page.getByText("[scripted] Dispatch has answered.")).toBeVisible({ timeout: 20000 });
  expect(await page.content()).not.toContain("SENTINEL-9917");

  // The customer can end a promise without asking.
  await page.getByRole("button", { name: "Cancel follow-up" }).click();
  await expect(page.getByLabel("Follow-up")).toHaveCount(0);

  // A text goes to the phone and an answer from the phone reaches the same conversation.
  const phone = await page.context().newPage();
  await phone.goto("/phone");
  await write(page, `Text me [[make_follow_up ${JSON.stringify({
    about: "An update by text", channel: "sms", check_at: at("17:00"), contact_by: at("17:30"),
    agreed_in_message: "$message",
  })}]]`);
  await expect(page.getByLabel("Follow-up")).toContainText("An update by text", { timeout: 20000 });
  await desk.getByText("Simulation clock").click();
  await desk.getByRole("button", { name: /Advance to/ }).first().click();
  await expect(phone.getByText("[scripted] Here is the update you were promised.")).toBeVisible({ timeout: 20000 });
  await phone.screenshot({ path: "test-results/phone.png", fullPage: true });
  expect(errors).toEqual([]);
  await desk.close();
});
