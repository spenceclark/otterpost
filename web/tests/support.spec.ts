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

test("what Otto knows about a customer shows on every parcel, and either side can remove it", async ({ page, browser }) => {
  test.setTimeout(60000);
  const desk = await browser.newPage({ viewport: { width: 1280, height: 900 } });
  await signIn(page, "/", "sam", "river-bank");
  await signIn(desk, "/dispatch", "dispatch", "mill-lane");
  const mine = page.getByLabel("What Otto knows about you");
  const theirs = desk.getByLabel("Known about this customer");
  const save = (note: string) => write(page, `${note} [[remember_customer ${JSON.stringify({ note, message: "$message" })}]]`);
  await expect(mine).toHaveCount(0);
  await page.getByLabel("Parcel", { exact: true }).selectOption("OP-1052");
  await save("Works nights.");
  await expect(mine).toContainText("Works nights.", { timeout: 20000 });
  await page.getByLabel("Parcel", { exact: true }).selectOption("OP-1061");
  await expect(mine).toContainText("OP-1052");
  await page.screenshot({ path: "test-results/known-customer.png", fullPage: true });

  await desk.getByRole("button", { name: /OP-1061/ }).click();
  await expect(theirs).toContainText("Works nights.");
  await desk.screenshot({ path: "test-results/known-dispatch.png", fullPage: true });
  await page.getByRole("button", { name: "Delete: Works nights." }).click();
  await expect(mine).toHaveCount(0);
  await expect(theirs).toHaveCount(0);

  await save("Has a dog.");
  await expect(theirs).toContainText("Has a dog.", { timeout: 20000 });
  await desk.getByRole("button", { name: "Withdraw: Has a dog." }).click();
  await expect(mine).toHaveCount(0);
  await expect(theirs).toHaveCount(0);
  await desk.getByRole("button", { name: /OP-1047/ }).click();
  await expect(desk.getByRole("heading", { name: /OP-1047/ })).toBeVisible();
  await expect(theirs).toHaveCount(0);
  await desk.close();
});

test("Dispatch turns an answer into a fact, approves it, and withdraws it", async ({ page, browser }) => {
  test.setTimeout(90000);
  const desk = await browser.newPage({ viewport: { width: 1280, height: 900 } });
  const errors: string[] = [];
  desk.on("pageerror", e => errors.push(e.message));
  await signIn(page, "/", "alex", "blue-gate");
  await signIn(desk, "/dispatch", "dispatch", "mill-lane");
  await write(page, `When? [[ask_colleague ${JSON.stringify({ title: "When is it out?", details: "Please ask the depot." })}]]`);
  await desk.getByRole("button", { name: /OP-1047/ }).click();
  const request = desk.getByLabel("Request", { exact: true });
  await request.getByRole("button", { name: "Claim request" }).click({ timeout: 20000 });
  await request.getByLabel("Source", { exact: true }).fill("Croydon depot");
  await request.getByLabel("Answer for Otto and the customer").fill("Back here. Routes are set at 07:30.");
  await expect(request.getByLabel("Depot handling this parcel")).toHaveValue("Croydon");
  await request.getByLabel("Confirmed with the source and safe to share").check();
  await request.getByRole("button", { name: "Send answer" }).click();

  await expect(desk.getByLabel("Latest answer")).toContainText("Routes are set at 07:30.");
  await desk.getByText("Save something about the depot").click();
  await desk.getByLabel("What is true").fill("Croydon sets its routes at 07:30. A hold can be placed at any time.");
  await desk.getByRole("button", { name: "Save as a draft" }).click();
  await expect(desk.getByText("Saved as a draft.")).toBeVisible();
  await expect(desk.getByLabel("What Otto knows about the depot")).toHaveCount(0);

  await desk.getByRole("button", { name: /^Knowledge/ }).click();
  const draft = desk.getByLabel("Waiting for a decision").getByLabel("Fact 1");
  await expect(draft).toContainText("Back here. Routes are set at 07:30.");
  await desk.screenshot({ path: "test-results/knowledge-draft.png", fullPage: true });
  await draft.getByRole("button", { name: "Approve" }).click();
  const used = desk.getByLabel("In use").getByLabel("Fact 1");
  await expect(used).toContainText("Approved by Robin Lee");
  await used.getByText("Change the words").click();
  await used.getByLabel("What is true").fill("Croydon sets its routes at 06:00.");
  await used.getByRole("button", { name: "Save as a draft" }).click();
  const second = desk.getByLabel("Waiting for a decision").getByLabel("Fact 2");
  await expect(second).toContainText("Would replace");

  // Beside the next request about a parcel that depot handles, and gone once it's withdrawn.
  await write(page, `Again? [[ask_colleague ${JSON.stringify({ title: "Any news?", details: "Please look." })}]]`);
  await desk.getByRole("button", { name: /OP-1047.*Alex/ }).click();
  await expect(desk.getByLabel("What Otto knows about the depot")).toContainText("routes at 07:30", { timeout: 20000 });
  await desk.screenshot({ path: "test-results/knowledge-request.png", fullPage: true });
  await desk.getByRole("button", { name: "Not right any more?" }).click();
  await second.getByRole("button", { name: "Reject" }).click();
  await expect(used.getByRole("button", { name: "OP-1047" })).toHaveCount(2);
  await desk.screenshot({ path: "test-results/knowledge.png", fullPage: true });
  await used.getByRole("button", { name: "Withdraw" }).click();
  await expect(desk.getByLabel("In use").getByLabel("Fact 1")).toHaveCount(0);
  await desk.getByText("No longer in use (2)").click();
  await expect(desk.getByText("Withdrawn by Robin Lee")).toBeVisible();
  expect(await page.content()).not.toContain("Croydon sets its routes");
  expect(errors).toEqual([]);
  await desk.close();
});

test("the overnight review drafts from Dispatch's answers, and a person decides", async ({ page, browser }) => {
  test.setTimeout(120000);
  const errors: string[] = [];
  const desk = await browser.newPage({ viewport: { width: 1280, height: 900 } });
  for (const tab of [page, desk]) tab.on("pageerror", e => errors.push(e.message));
  await signIn(page, "/", "alex", "blue-gate");
  await signIn(desk, "/dispatch", "dispatch", "mill-lane");
  const request = desk.getByLabel("Request", { exact: true });
  const mark = (finding: object) => `[[finding ${JSON.stringify(finding)}]]`;
  let asked = 0;
  async function answer(words: string, justThis = false) {
    await desk.getByRole("button", { name: /OP-1047.*Alex/ }).click();
    const details = `Question ${++asked} for the review.`;
    await write(page, `When? [[ask_colleague ${JSON.stringify({ title: "When?", details })}]]`);
    // An earlier request may still be open. Claiming it while Otto adds to it is refused.
    await expect(request).toContainText(details, { timeout: 20000 });
    await request.getByRole("button", { name: "Claim request" }).click();
    await request.getByLabel("Source", { exact: true }).fill("Croydon depot");
    await request.getByLabel("Answer for Otto and the customer").fill(words);
    if (justThis) await request.getByLabel("Just this case").check();
    await request.getByLabel("Confirmed with the source and safe to share").check();
    await request.getByRole("button", { name: "Send answer" }).click();
    await expect(request).toHaveCount(0);
  }
  const knowledge = desk.getByRole("button", { name: /^Knowledge/ });
  const nights = desk.getByLabel("Overnight review");
  const tonight = nights.getByRole("button", { name: "Run tonight’s review now" });

  // Whatever the tests before this one left to read.
  await knowledge.click();
  await tonight.click();
  await expect(nights).toContainText("No answers waiting to be read.", { timeout: 20000 });
  await expect(tonight).toBeEnabled();

  await answer("It fell off the shelf. " + mark({ kind: "new", fact: "Not for the record." }), true);
  await expect(desk.getByText("Just this case, so the overnight review leaves it out")).toBeVisible();
  await knowledge.click();
  await expect(nights).toContainText("No answers waiting to be read.");
  await answer("Back here. " + mark({ kind: "new", fact: "Croydon sets its routes at 07:30." }));
  await knowledge.click();
  await expect(nights).toContainText("1 answer to read.");
  await tonight.click();
  await expect(nights).toContainText("Read 1 answer. 1 new draft.", { timeout: 20000 });
  const card = (group: string, words: string) => desk.getByLabel(group).getByRole("article").filter({ hasText: words });
  const first = card("Waiting for a decision", "routes at 07:30");
  const number = Number((await first.getAttribute("aria-label"))!.replace("Fact ", ""));
  await expect(first).toContainText("Written by Overnight review");
  await expect(first).toContainText("Back here.");
  await expect(desk.getByText("Not for the record.")).toHaveCount(0);
  await first.getByRole("button", { name: "Approve" }).click();
  const old = card("In use", "routes at 07:30");
  await expect(old).toBeVisible();

  // Later the depot says something else. Nothing changes until somebody decides.
  await answer(mark({ kind: "contradicts", fact_number: number, fact: "Croydon sets its routes at 06:00.",
    question: "Is that every day?" }));
  await knowledge.click();
  await tonight.click();
  await expect(nights).toContainText("1 contradiction", { timeout: 20000 });
  await expect(knowledge).toContainText("1 to decide");
  await expect(old).toContainText("An answer disagrees");
  await expect(old).toContainText("He’s told that an answer disagrees");
  await expect(old).toContainText(`See fact ${number + 1}`);
  const second = card("Waiting for a decision", "routes at 06:00");
  await expect(second).toContainText(`Contradicts fact ${number}`);
  await expect(second).toContainText("Would replace");
  await expect(second).toContainText("Find out before you approve it");
  await expect(second).toContainText("Is that every day?");
  await desk.screenshot({ path: "test-results/review.png", fullPage: true });

  // Otto puts a request off with that fact in front of him, so somebody is asked about it now.
  await write(page, `Later? [[ask_colleague ${JSON.stringify({ title: "Which van?", details: "Once it is known.",
    answer_from: at("23:30") })}]]`);
  const queued = desk.getByRole("button", { name: /OP-1047.*Alex/ });
  await expect(queued).toContainText("Does it have to wait?", { timeout: 20000 });
  await queued.click();
  const wait = desk.getByLabel("Does it have to wait?");
  await expect(wait).toContainText("routes at 07:30");
  await expect(wait).toContainText("disagrees, and he’s told so");
  await desk.screenshot({ path: "test-results/wait.png", fullPage: true });
  await wait.getByRole("button", { name: "No, we can look now" }).click();
  await expect(wait).toHaveCount(0);
  await expect(request).toContainText("min left");
  await expect(queued).toContainText("Which van?");
  expect(await page.content()).not.toContain("routes at 07:30");
  await knowledge.click();
  await second.getByRole("button", { name: "Approve" }).click();
  await expect(card("In use", "routes at 06:00")).toBeVisible();
  await expect(old).toHaveCount(0);
  await desk.getByText(/No longer in use/).click();
  await expect(desk.getByLabel(`Fact ${number}`, { exact: true })).toContainText("Replaced by Robin Lee");

  await answer("[[fail]]");
  await knowledge.click();
  await tonight.click();
  await expect(nights).toContainText("Trying again soon", { timeout: 20000 });
  await expect(tonight).toBeDisabled();
  await nights.screenshot({ path: "test-results/review-trying.png" });
  expect(errors).toEqual([]);
  await desk.close();
});
