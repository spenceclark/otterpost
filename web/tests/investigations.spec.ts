import { execFileSync } from "node:child_process";
import { resolve } from "node:path";
import { expect, test, type Page } from "@playwright/test";

// Deliberately consumes one fresh fixture. Never restart a worker on a user's normal stack.
test("one parcel across a closed tab, two shifts and an overnight worker replacement", async ({ browser }) => {
  const project=process.env.COMPOSE_PROJECT_NAME ?? "";
  test.skip(process.env.INVESTIGATION_E2E !== "1" || process.env.OTTERPOST_E2E !== "1" ||
    !project.startsWith("otterpost_") || !project.endsWith("_check") || project.length<=16 ||
    !Array.from(project).every(c=>"abcdefghijklmnopqrstuvwxyz0123456789_".includes(c)) ||
    !process.env.COMPOSE_FILE?.endsWith("compose.investigations.yaml"));
  test.setTimeout(180_000);
  const customer=await browser.newContext({viewport:{width:1280,height:870}});
  const alex=await customer.newPage();
  const desk=await browser.newPage({viewport:{width:1360,height:900}});
  const signIn=async (page:Page,route:string,user:string,pw:string)=>{
    if (page.url()==="about:blank") await page.goto(route);
    await page.getByLabel("Username").fill(user);
    await page.getByLabel("Password").fill(pw);
    await page.getByRole("button",{name:"Sign in"}).click();
    await expect(page.locator(".account")).toBeVisible({timeout:15000});
    if(route==="/dispatch") await page.getByRole("button",{name:"OP-1082"}).click();
    await expect(page.getByRole("heading",{name:route==="/dispatch"?"Alex Morgan":"Conversation with Otto"}).first()).toBeVisible();
  };
  const advance=async (local:string, deliver=false)=>{
    const controls=desk.locator(".controls");
    if (!(await controls.getByLabel("London date and time").isVisible())) await controls.locator("summary").click();
    await controls.getByLabel("London date and time").fill(local);
    await controls.getByRole("button",{name:deliver?"Deliver at this time":"Advance time"}).click();
    await expect(desk.locator(".account")).toContainText(local.slice(-5));
  };
  const chat=async (body:string)=>{
    await alex.getByLabel("Message for Otto").fill(body);
    await alex.getByRole("button",{name:"Send message"}).click();
  };
  await signIn(alex,"/","alex","blue-gate");
  await signIn(desk,"/dispatch","dispatch","mill-lane");
  await expect(alex.getByText("Text me if it’s late")).toHaveCount(0);
  await chat("When is my parcel due?");
  await alex.getByRole("button",{name:"Yes please"}).click({timeout:15000});
  await alex.getByRole("button",{name:"Cancel follow-up"}).click();
  await expect(alex.locator(".promise")).toHaveCount(0);
  await chat("It was delayed yesterday. Can it still arrive tonight?");
  await expect(alex.getByRole("button",{name:"Yes please"})).toBeVisible({timeout:15000});
  await alex.getByRole("button",{name:"Yes please"}).click();
  await expect(alex.locator(".promise")).toContainText("20:30",{timeout:15000});
  await alex.close();
  await advance("2026-12-21T20:30");
  await expect(desk.locator(".shift")).toContainText("updated delivery estimate",{timeout:15000});
  const phone=await customer.newPage();
  await phone.goto("/phone");
  const texts=phone.getByRole("list",{name:"Simulated texts"});

  await expect(texts.locator("li")).toHaveCount(1);
  const sms=async (body:string)=>{
    await phone.getByLabel("Simulated SMS reply").fill(body);
    await phone.getByRole("button",{name:"Reply by SMS"}).click();
  };
  await desk.getByRole("button",{name:"Claim request"}).click();
  await expect(desk.locator(".shift")).toContainText("Claimed by Robin Lee");
  await sms("I'm heading out at nine. Is it likely to arrive before then?");
  await expect(texts.locator("li")).toHaveCount(3,{timeout:15000});
  await expect(desk.locator(".shift")).toContainText("21:00");
  await desk.getByRole("button",{name:"Review updated request"}).click();
  const report=desk.locator(".shift form.report:visible").first();
  await report.getByLabel("Source",{exact:true}).fill("Bromley depot");
  await report.getByLabel("Customer-safe finding").fill("The van broke down. The parcel is expected back tonight. Routes are allocated tomorrow morning.");
  await report.getByLabel("Next useful check").fill("2026-12-22T08:00");
  await report.getByLabel("Private call notes").fill("Only for staff 456");
  await report.getByRole("checkbox").check();
  await report.getByRole("button",{name:"Return finding to case"}).click();
  await expect(texts.locator("li")).toHaveCount(4,{timeout:15000});
  await sms("I'm only home until midday tomorrow.");
  await expect(texts.locator("li")).toHaveCount(6,{timeout:15000});
  await desk.getByRole("button",{name:"Sign out"}).click();
  await expect(desk.getByLabel("Username")).toBeVisible();
  execFileSync("docker",["compose","up","-d","--force-recreate","--no-deps","--wait","otto"],{
    cwd:resolve(process.cwd(),".."),timeout:75_000,
  });
  await signIn(desk,"/dispatch","terri","morning-shift");
  await advance("2026-12-22T08:02");
  const summary=desk.locator(".shift");
  await expect(summary).toContainText("Confirm route allocation",{timeout:15000});
  for (const text of ["Robin Lee","van broke down","21:00","12:00","28 min left","Owner · Otto"])
    await expect(summary).toContainText(text);
  await desk.getByRole("button",{name:"Claim request"}).click();
  await expect(summary).toContainText("Claimed by Terri Walsh");
  await advance("2026-12-22T08:12");
  await report.getByLabel("Customer-safe finding").fill("Your parcel is on a route.");
  await report.getByText("Estimated delivery window").click();
  await report.getByLabel("Earliest").fill("2026-12-22T10:00");
  await report.getByLabel("Latest").fill("2026-12-22T11:00");
  await report.getByRole("checkbox").check();
  await report.getByRole("button",{name:"Return finding to case"}).click();
  await expect(texts.locator("li")).toHaveCount(7,{timeout:15000});
  await advance("2026-12-22T08:30");
  await advance("2026-12-22T10:24",true);
  await expect(summary).toContainText("Delivery confirmed");
  await expect(texts.locator("li")).toHaveCount(7);
  const path="/parcels/OP-1082";
  const agent=await (await desk.request.get("/api/dispatch"+path)).json();
  const client=await (await phone.request.get("/api/me"+path)).json();
  expect(agent.investigation.outcomes.map((o:{state:string})=>o.state)).toEqual(["cancelled","fulfilled","fulfilled"]);
  expect(agent.investigation.reports.map((f:{author:string})=>f.author)).toEqual(["Robin Lee","Terri Walsh"]);
  expect(agent.investigation.task).toBeNull();
  expect(JSON.stringify(client)).not.toContain("Only for staff");
  expect(client.investigation.closed).toBe(true);
  await customer.close();
  await desk.close();
});
