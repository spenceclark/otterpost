import { execFileSync } from "node:child_process";
import { mkdirSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";
import { expect, test, type Page } from "@playwright/test";
import type { Parcel } from "../src/demo";

// Paid and stateful. Each take needs its own fresh disposable project.
// Only the people, clock and evidence are fixtures. Read the actual promise before advancing.
test("DeepSeek across shifts", async ({ browser,baseURL },testInfo) => {
  const variant = process.env.OTTERPOST_TAKE;
  const project = process.env.COMPOSE_PROJECT_NAME ?? "";
  test.skip(!["main","alternative"].includes(variant ?? "") ||
    process.env.OTTERPOST_CAMPAIGN !== "1" || process.env.OTTERPOST_E2E !== "1" ||
    process.env.MODEL_PROVIDER !== "openrouter" || process.env.LIVE_SMS_ENABLED !== "false" ||
    !project.startsWith("otterpost_") || !project.endsWith("_check") || project.length<=16 ||
    !Array.from(project).every(c=>"abcdefghijklmnopqrstuvwxyz0123456789_".includes(c)) ||
    process.env.COMPOSE_FILE !== "compose.yaml;compose.frozen.yaml;compose.investigations.yaml");
  expect(baseURL).toBe("http://127.0.0.1:"+process.env.OTTERPOST_PORT);
  test.setTimeout(600_000);
  const alt=variant==="alternative";
  // A failed take must never overwrite the reviewed screenshots and transcript.
  const out=testInfo.outputPath(alt?"alternative":"main");
  mkdirSync(out,{recursive:true});
  const context=await browser.newContext({viewport:{width:1360,height:880}});
  const web=await context.newPage();
  const desk=await browser.newPage({viewport:{width:1440,height:960}});
  for(const page of [desk,web])page.setDefaultTimeout(25_000);
  const ref="OP-1082";
  const read=async(page=desk):Promise<Parcel>=>{
    const response=await page.request.get("/api/"+(page===desk?"dispatch":"me")+"/parcels/"+ref);
    expect(response.ok()).toBe(true);
    return response.json();
  };
  const wait=async (fn:(p:Parcel)=>boolean,what:string)=>{
    await expect.poll(async()=>fn(await read()),{timeout:110_000,message:what,intervals:[500,800,1250]}).toBe(true);
    return (await read()).investigation!;
  };
  const capture=async(page:Page,name:string)=>{
    await page.evaluate(()=>document.fonts.ready.then(()=>true));
    await page.mouse.move(1,1);
    await page.evaluate(()=>window.scrollTo(0,0));
    expect(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth+1)).toBe(true);
    await page.screenshot({path:resolve(out,name+".png"),animations:"disabled",caret:"hide"});
  };
  const sign=async(page:Page,user:string,password:string)=>{
    if(page.url()==="about:blank") await page.goto(page===desk?"/dispatch":"/");
    await page.getByLabel("Username").fill(user);
    await page.getByLabel("Password").fill(password);
    await page.getByRole("button",{name:"Sign in"}).click();
    await expect(page.locator(".account")).toBeVisible({timeout:20000});
    const session=await (await page.request.get("/api/session")).json();
    expect(session.sms_mode).toBe("simulated");
    expect(session.model_provider).toBe("openrouter");
    if(page===desk)await desk.getByRole("button",{name:ref}).click();
    await expect(page.getByRole("heading",{name:page===desk?"Alex Morgan":"Conversation with Otto"}).first()).toBeVisible();
  };
  const advance=async (when:string,delivery=false)=>{
    const clock=desk.locator(".controls").filter({hasText:"Simulation clock"});
    const field=clock.getByLabel("London date and time");
    const local=when.slice(0,16);
    if(!(await field.isVisible()))await clock.locator("summary").click();
    await field.fill(local);
    await clock.getByRole("button",{name:delivery?"Deliver at this time":"Advance time"}).click();
    await expect(desk.locator(".account")).toContainText(local.slice(-5),{timeout:10000});
    if(!delivery)await clock.locator("summary").click();
  };
  const plus=(iso:string,minutes:number)=>new Date(Date.parse(iso)+minutes*60000).toISOString();
  const signOut=async()=>{
    await desk.getByRole("button",{name:"Sign out"}).click();
    await expect(desk.getByLabel("Username")).toBeVisible();
  };
  const chat=async (body:string)=>{
    const count=await web.locator(".conversation li").count();
    await web.getByLabel("Message for Otto").fill(body);
    await web.getByRole("button",{name:"Send message"}).click();
    await expect(web.locator(".conversation li").nth(count+1)).toBeVisible({timeout:100_000});
    const state=(await read(web)).investigation!;
    console.log("Web",body, (await read(web)).timeline.at(-1)?.body);
    return state;
  };
  await sign(web,"alex","blue-gate");
  await sign(desk,"dispatch","mill-lane");
  expect((await read()).investigation!.outcomes).toHaveLength(0);
  expect((await read()).timeline.some(e=>e.source==="Alex Morgan")).toBe(false);
  await expect(web.getByText("Text me if it’s late")).toHaveCount(0);
  let state=await chat(alt?
    "I'm leaving the office. Please text me at 20:25 only if the parcel hasn't arrived.":
    "Hi Otto, my parcel was delayed yesterday. Is it actually going to arrive tonight?");
  if(alt){
    if(state.offer)state=await chat("Yes please");
    expect(state.promise?.channel).toBe("sms");
    expect(state.promise?.review.slice(11,16)).toBe("20:25");
    state=await chat("Could we make that quarter to nine instead?");
    expect(state.promise?.review.slice(11,16)).toBe("20:45");
  }else{
    const request=state.offer?.channel==="sms" && state.offer.kind==="late"?"Yes please":
      state.offer?"Yes please. Could you text me if it still hasn't arrived by then? I won't be on the website.":
        "Could you text me if it still hasn't arrived by 20:30? I'll be offline.";
    state=await chat(request);
    if(state.offer)state=await chat("Yes please");
  }
  const first=state.promise!;
  expect(first?.kind).toBe("late");
  expect(first).not.toHaveProperty("backup");
  expect(first.channel).toBe("sms");
  await expect(web.locator(".promise")).toContainText(first.review.slice(11,16));
  await capture(web,"01-agreement");
  await web.close();
  const phone=await context.newPage();
  await phone.setViewportSize({width:412,height:892});
  await phone.goto("/phone");
  const inbox=phone.getByRole("list",{name:"Simulated texts"});
  const sms=async (body:string)=>{
    const count=await inbox.locator("li").count();
    await phone.getByLabel("Simulated SMS reply").fill(body);
    await phone.getByRole("button",{name:"Reply by SMS"}).click();
    await expect(inbox.locator("li").nth(count+1)).toBeVisible({timeout:105_000});
    console.log("SMS",body,await inbox.locator("li p").last().textContent());
  };
  if(alt){
    await advance("2026-12-21T20:25");
    expect((await read(phone)).timeline.filter(e=>e.source==="Simulated SMS")).toHaveLength(0);
  }
  await advance(first.review);
  await expect(inbox.locator("li")).toHaveCount(1,{timeout:105_000});
  expect((await read()).investigation!.outcomes!.find(o=>o.id===first.id)?.state).toBe("fulfilled");
  const firstReply=(await read()).timeline.find(entry=>entry.covers===first.id);
  expect(firstReply?.author,"The worker should answer this check without needing its outage draft").toBe("Otto");
  await capture(phone,"02-delay");
  const claim=desk.getByRole("button",{name:"Claim request"});
  const shift=desk.locator(".shift");
  if((await read()).investigation?.task)await claim.click();
  await advance(plus(first.review,1));
  // Otto can offer any reasonable check time. Alex's departure must still be in the future.
  const departure=alt?"22:00":plus(first.review,30).slice(11,16);
  await sms(alt?"I'm leaving at 22:00. Could someone call the depot to find out what's happening?":
    `I'm heading out at ${departure}. Is it likely to arrive before then?`);
  if(!(await read()).investigation?.task)await sms("Could you ask the depot for an updated delivery time?");
  await expect(shift).toContainText(departure);
  if(!(await read()).investigation?.task?.claimant)await claim.click();
  await expect(shift).toContainText("Claimed by Robin Lee");
  const review=desk.getByRole("button",{name:"Review updated request"});
  if(await review.isVisible())await review.click();
  await advance(plus(first.review,6));
  const form=shift.locator("form.report:visible").first();
  const sendReport=async(summary:string,early:string,late?:string)=>{
    if (await review.isVisible()) await review.click();
    const n=await inbox.locator("li").count();
    await form.getByLabel("Source",{exact:true}).fill(alt?"Croydon depot":"Bromley depot");
    await form.getByLabel("Customer-safe finding").fill(summary);
    if(late){
      await form.getByText("Estimated delivery window").click();
      await form.getByLabel("Earliest").fill(early);
      await form.getByLabel("Latest").fill(late);
    }else await form.getByLabel("Next useful check").fill(early);
    await form.getByLabel("Private call notes").fill("Staff only 845");
    await form.getByRole("checkbox").check();
    const previous=(await read()).investigation!.task!;
    const submit=()=>Promise.all([
      desk.waitForResponse(res=>res.url().endsWith("/api/investigations/"+ref) && res.request().method()==="POST"),
      form.getByRole("button",{name:"Return finding to case"}).click()
    ]);
    let [receipt]=await submit();
    if(receipt.status()===409){
      // A simulator tick may advance the case revision after the form rendered.
      // Preserve the finding only if the same operator still has the exact same request.
      const current=(await read()).investigation!.task!;
      expect(current.id).toBe(previous.id);
      expect(current.revision).toBe(previous.revision);
      expect(current.claimant).toBe(previous.claimant);
      await expect(form.getByLabel("Customer-safe finding")).toHaveValue(summary);
      await expect(form.getByRole("checkbox")).toBeChecked();
      [receipt]=await submit();
    }
    expect(receipt.status(),"Dispatch finding must be accepted before waiting for Otto").toBeLessThan(300);
    await expect(shift).toContainText(summary);
    await expect(inbox.locator("li").nth(n)).toBeVisible({timeout:105_000});
  };
  await capture(desk,"03-robin");
  await sendReport(alt?"The driver had to turn back after a road closure. The next routes are assigned from 07:30 tomorrow.":
      "The van broke down. The parcel is expected back tonight. Routes are allocated from 08:00 tomorrow.",
      alt?"2026-12-22T07:30":"2026-12-22T08:00");
  expect((await read()).investigation!.reports!.at(-1)?.shared).toBeTruthy();
  await advance(plus(first.review,9));
  await sms(alt?"Change of plan. I can only stay in until 11 tomorrow.":"I'm only going to be home until midday tomorrow.");
  const second=(await read()).investigation!.promise!;
  console.log("Saved follow-up",second);
  expect(second?.channel).toBe("sms");
  expect(second).not.toHaveProperty("backup");
  expect(second.kind).toBe("update");
  expect(second.review.slice(0,16)>=(alt?"2026-12-22T07:30":"2026-12-22T08:00")).toBe(true);
  expect(second.deadline.slice(0,16)<(alt?"2026-12-22T11:00":"2026-12-22T12:00")).toBe(true);
  expect(second.state).toBe("active");
  await capture(phone,"04-plan");
  await signOut();
  execFileSync("docker",["compose","up","-d","--force-recreate","--no-deps","--wait","otto"],{
    cwd:resolve(".."),timeout:90_000,
  });
  await sign(desk,"terri","morning-shift");
  const before=await inbox.locator("li").count();
  await advance(second.review);
  await wait(p=>!!p.investigation?.task && !!p.investigation.promise?.checked,"Morning task");
  await expect(shift).toContainText("Robin Lee");
  await expect(shift).toContainText(alt?"11:00":"12:00");
  await expect(shift).toContainText(second.deadline.slice(11,16));
  await expect(shift).toContainText("Owner · Otto");
  await expect(inbox.locator("li")).toHaveCount(before);
  await capture(desk,"05-terri");
  await claim.click();
  await expect(shift).toContainText("Claimed by Terri Walsh");
  if(alt){
    await desk.getByRole("button",{name:"No answer yet"}).click();
    await expect(shift).toContainText("No answer at");
    await advance(plus(second.deadline,-5));
    await expect(inbox.locator("li")).toHaveCount(before+1,{timeout:30000});
    expect((await read()).investigation!.outcomes!.find(o=>o.id===second.id)?.state).toBe("fulfilled");
    await capture(phone,"06-holding");
    await advance(plus(second.deadline,4));
  } else {
    const minutes=Math.min(12, Math.floor((Date.parse(second.deadline)-Date.parse(second.review))/120000));
    await advance(plus(second.review,minutes));
  }
  // Supply a future depot estimate even when the planner chooses a later review.
  const current=(await read()).clock_at;
  const later=(a:string,b:string)=>Date.parse(a)>Date.parse(b)?a:b;
  const windowStart=later("2026-12-22T10:00Z",plus(current,5)).slice(0,16);
  const windowEnd=later(alt?"2026-12-22T10:45Z":"2026-12-22T11:00Z",plus(windowStart+"Z",25)).slice(0,16);
  await sendReport("The driver has your parcel on this morning’s route.",windowStart,windowEnd);
  expect((await read()).investigation!.reports!.at(-1)?.shared).toBeTruthy();
  await capture(phone,"07-estimate");
  const arrival=plus(windowStart+"Z",24);
  if(!alt && Date.parse(second.deadline)<Date.parse(arrival))await advance(second.deadline);
  await advance(arrival,true);
  await expect(shift).toContainText("Delivery confirmed");
  await capture(desk,"08-delivered");
  const final=await read();
  const client=await read(phone);
  await expect(inbox.locator("li")).toHaveCount(before+(alt?2:1));
  expect(JSON.stringify(client)).not.toContain("Staff only 845");
  expect(client.investigation?.promise).toBeNull();
  const outcomes=final.investigation!.outcomes!;
  // An extra update while Robin investigates is legitimate if her answer fulfilled it.
  const sent=outcomes.filter(o=>o.state==="fulfilled");
  expect(sent.map(o=>o.id)).toEqual(expect.arrayContaining([first.id,second.id]));
  expect(outcomes.filter(o=>o.state==="replaced")).toHaveLength(alt?1:0);
  expect(sent.length+(alt?1:0)).toBe(outcomes.length);
  expect(final.investigation?.reports?.map(x=>x.author)).toEqual(["Robin Lee","Terri Walsh"]);
  expect(final.investigation?.closed).toBe(true);
  expect(final.investigation?.task).toBeNull();
  const transcript=client.timeline.map(({occurred_at,source,body})=>({occurred_at,source,body}));
  writeFileSync(resolve(out,"transcript.json"),JSON.stringify({
    variant,model:process.env.MODEL_ID,transport:client.sms_mode,transcript,
    outcomes:final.investigation?.outcomes,
    receipts:final.timeline.filter(e=>e.author).map(({occurred_at,author,covers,finding_id})=>({occurred_at,author,covers,finding_id})),
    toolHistory:final.timeline.filter(e=>e.body.startsWith("Tools ·")).map(e=>[e.occurred_at,e.body])
  },null,2)+"\n");
  await context.close();
  await desk.close();
});
