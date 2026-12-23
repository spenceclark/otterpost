// Execute from the repository root on a dedicated, synthetic local stack.
import { chromium, expect } from "@playwright/test";
import { execFile } from "node:child_process";
import { promisify } from "node:util";
import { join } from "node:path";
import { Recorder, button, delay, portal, visible } from "./screen.mjs";

const run = promisify(execFile);
const scene=process.argv[2];
const env=process.env;
if (!/^otterpost_takes_\w+_check$/.test(env.COMPOSE_PROJECT_NAME ?? "") ||
    env.MODEL_PROVIDER!=="scripted" || env.OTTERPOST_E2E!=="1" || env.LANGSMITH_TRACING!=="false" ||
    env.OTTERPOST_URL!=="http://127.0.0.1:"+env.OTTERPOST_PORT ||
    env.COMPOSE_FILE!==["compose.yaml",scene==="04b"?"compose.12.1.yaml":"compose.frozen.yaml"].join(process.platform==="win32"?";":":")) {
  throw Error("Use a disposable local recording project.");
}
env.EXCLUDED_EVENTS=scene.startsWith("03")?"followup.due":"";
async function docker(...args) {
  return (await run("docker",args,{windowsHide:true,timeout:180000})).stdout.trim();
}
const compose=(...args)=>docker("compose",...args);
const sql=query=>compose("exec","-T","db","psql","-U","otterpost","-Atc",query);
const check=(query,result)=>expect.poll(()=>sql(query),{timeout:24000,intervals:[500,1000]}).toBe(result);
const replace=()=>compose("up","-d","--no-deps","--force-recreate","--wait","otto");
const folder=env.OTTERPOST_TAKES_DIR ?? "dist/recording";
const rec=new Recorder(scene,folder);
const browser=await chromium.launch({channel:env.PLAYWRIGHT_CHANNEL || "chrome",headless:true,
  args:["--disable-background-timer-throttling","--disable-renderer-backgrounding","--disable-backgrounding-occluded-windows"]});
let alex,desk,control;
const a = name=>button(alex,name);
const d = name=>button(desk,name);
const title=(tab,name)=>visible(tab.getByRole("heading",{name,exact:true}));
const deskLog=()=>desk.getByRole("list",{name:"Case activity"});
const act=async name=>{
  await button(control,name).click();
  await delay(540);
};

async function promise(name="01-promise") {
  await rec.start(alex,name);
  await rec.still("alex-out-for-delivery");
  await rec.click(a("Text me if it’s late"));
  await title(alex,"Otto will check at 18:30");
  await rec.still("promise-1830");
  await rec.stop();
}
async function failed(attempt) {
  await act("Report failed attempt");
  await title(alex,"Delivery attempted");
  await expect(deskLog().getByText(/The driver couldn’t complete delivery/)).toHaveCount(attempt);
}
async function claim() {
  await visible(d("Claim depot call"));
  await rec.still("depot-call-open");
  await rec.click(d("Claim depot call"));
  await visible(desk.getByLabel("Verified finding for Otto"));
  await rec.still("depot-call-claimed");
}
async function complete(text,attempt=1) {
  await rec.type(desk.getByLabel("Verified finding for Otto"),text);
  await rec.still("verified-entrance",1700);
  await rec.click(d("Return finding"));
  await visible(desk.getByText(/^Courier receipt · /));
  await expect(alex.getByText(/^Redelivery confirmed for /)).toHaveCount(attempt,{timeout:16000});
  await rec.still("courier-receipt-"+attempt);
}
async function customer(name, state) {
  await rec.start(alex,name);
  await rec.still(state,4200);
  await rec.stop();
}

async function parcel() {
  await promise();
  await alex.close();
  await act("Advance to 18:20");
  await replace();
  await visible(desk.getByText(/Delay text at 18:30 · scheduled/));
  await expect(desk.getByText(/Otto is offline/)).toHaveCount(0,{timeout:15000});
  await rec.start(desk,"02-promise-survives","summary");
  await rec.still("worker-replaced-1820");
  await act("Advance to check");
  await visible(desk.getByText(/Delay text sent/).first());
  await rec.still("dispatch-text-sent");
  await rec.stop();
  alex=await portal(browser,"alex");
  const phone=await portal(browser,"alex",true);
  await title(alex,"Delay text sent");
  await rec.start(alex,"03-text-and-reply");
  await rec.still("reopened-single-text");
  const message="Has the courier sent an update?";
  await phone.getByLabel("Simulated SMS reply").fill(message);
  await button(phone,"Reply by SMS").click();
  await visible(alex.getByRole("log").getByText(message));
  await visible(alex.getByText(/Thanks, I’ve received/));
  await rec.still("alex-replies-by-sms",3600);
  await failed(1);
  await rec.still("access-needed");
  await rec.stop();
  await phone.close();
  await rec.start(desk,"04-claim-depot-call");
  await claim();
  await rec.stop();
  await replace();
  const sam=await portal(browser,"sam");
  await visible(sam.locator(".hero").getByText("OP-1052",{exact:true}));
  await rec.start(sam,"05-sam-asks");
  await rec.still("sam-parcel");
  await rec.type(sam.getByLabel("Message for Otto"),"Any news on my parcel?");
  await rec.click(button(sam,"Send message"));
  await visible(sam.getByText(/latest delivery estimate is 19:00/));
  await rec.still("sam-receives-update");
  await rec.stop();
  await sam.close();
  await rec.start(desk,"06-return-finding");
  await visible(desk.getByLabel("Verified finding for Otto"));
  await rec.still("claim-survived-restart");
  await complete("Driver confirmed access via Mill Lane. Blue gate opens at 09:00.");
  await rec.stop();
  await customer("07-confirmed-window","tuesday-redelivery");
  await act(/Next morning review/);
  await visible(desk.getByText(/22 Dec · 08:00 London/).first());
  await rec.start(desk,"08-morning-review","summary");
  await rec.still("morning-review",3500);
  await rec.stop();
  await act("Stage partner delivery");
  await rec.start(alex,"09-partner-confirms");
  await rec.still("awaiting-partner-poll");
  await act(/Next poll/);
  await title(alex,"Delivered");
  await rec.still("delivery-confirmed",4000);
  await rec.stop();
  await check("SELECT count(simulated_receipt) FROM otterpost.sms_outbox","1");
  await check("SELECT count(*) FROM otterpost.courier_receipts","1");
}

async function offline() {
  await promise();
  const offlineNotice=desk.getByText(/Otto is offline/);
  await rec.start(desk,"02-otto-offline","reply");
  await rec.still("otto-owns-promise");
  try {
    await compose("stop","otto");
    await visible(offlineNotice);
    await rec.still("worker-offline");
    await rec.click(d("Take ownership"));
    await visible(desk.locator(".case dd").filter({hasText:/^Dispatch$/}));
    await rec.still("dispatch-takes-ownership");
    const message="I'll call the depot and check the entrance for you.";
    await rec.type(desk.getByLabel("Customer reply"),message);
    await rec.still("staff-reply-draft",1700);
    await rec.click(d("Send as Dispatch"));
    await visible(alex.getByRole("log").getByText(message));
    await rec.still("staff-reply-sent");
    await rec.stop();
    await rec.start(alex,"03-human-reply-and-delivery");
    await rec.still("alex-sees-dispatch");
    await act(/Deliver at 18:29/);
    await title(alex,"Delivered");
    await rec.still("delivered-1829");
    await act("Advance beyond cancelled check");
    await visible(alex.getByText(/18:31 London/).first());
    await rec.still("no-text-after-deadline");
    await rec.stop();
  } finally {
    await compose("up","-d","--no-deps","--wait","otto");
  }
  await expect(offlineNotice).toHaveCount(0,{timeout:16000});
  for (let n=0;n<2;n++) {
    await act("Replay case events");
    await check("SELECT count(*) FROM otterpost.deliveries WHERE acknowledged_at IS NULL","0");
  }
  await check("SELECT count(*) FROM otterpost.sms_outbox","0");
  await expect(alex.getByText(/I'll call the depot/)).toHaveCount(1);
  await rec.start(desk,"04-dispatch-after-restart","summary");
  await rec.still("owner-retained-after-replay",4300);
  await rec.stop();
}

async function restricted() {
  if(scene==="03a") {
    const notes=desk.getByRole("region",{name:"Internal notes"});
    await desk.evaluate(()=>document.body.dataset.frame="notes");
    await notes.getByLabel("Note applies to").selectOption("delivery");
    await rec.start(desk,"01-shared-instruction","notes");
    await rec.still("delivery-note-empty");
    for(const n of [3,4]) {
      if(n===4) await rec.click(d("Correct note"));
      const input=notes.getByLabel("Internal instruction");
      if(n===3) await rec.type(input,"Mill Lane gate 3");
      else {
        await rec.click(input);
        await input.press("End");
        await input.press("Backspace");
        await input.press("4");
        await delay(1400);
      }
      await rec.click(notes.getByRole("checkbox"));
      await rec.still("verified-gate-"+n,1800);
      await rec.click(d(n===3?"Share note":"Save correction"));
      const instruction = "Mill Lane gate "+n;
      await visible(notes.locator("article").getByText(instruction,{exact:true}));
      await visible(deskLog().getByText(instruction,{exact:true}));
      await expect(d("Correct note")).toBeEnabled({timeout:15000});
      await delay(1600);
      await rec.still(n===3?"shared-gate-3":"corrected-gate-4",3200);
    }
    await rec.stop();
    await rec.start(desk,"02-private-note","private");
    const note="Call the supervisor before changing the route.";
    await rec.still("staff-only-form");
    await rec.type(desk.getByLabel("Private note",{exact:true}),note);
    await rec.still("private-note-draft",1700);
    await rec.click(d("Save private note"));
    await visible(deskLog().getByText(note));
    await expect(alex.getByText(/Mill Lane|supervisor/)).toHaveCount(0);
    await rec.still("staff-only-note");
    await rec.stop();
  }
  await promise(scene==="03a"?"03-promise":"01-promise");
  await check("SELECT count(*) FROM otto.private_checks WHERE status='waiting'","1");
  await act("Advance to 18:20");
  await replace();
  await visible(alex.getByText(/18:20 London/).first());
  if(scene==="03a") {
    await rec.start(alex,"04-private-check");
    await rec.still("still-waiting-1820");
    await act("Advance to check");
    await title(alex,"Delay text sent");
    await rec.still("one-text-1830",4200);
    await rec.stop();
    await check("SELECT count(*) FROM otto.inbox WHERE event_type='followup.due' AND source='scheduler'","1");
    await check("SELECT count(simulated_receipt) FROM otterpost.sms_outbox","1");
    await rec.start(desk,"05-dispatch-receipt","summary");
    await rec.still("single-receipt",4100);
    await rec.stop();
  } else {
    await rec.start(alex,"02-one-minute-early");
    await rec.still("waiting-before-delivery");
    await act(/Deliver at 18:29/);
    await title(alex,"Delivered");
    await rec.still("cancelled-1829");
    await act("Advance beyond cancelled check");
    await visible(alex.getByText(/18:31 London/).first());
    await rec.still("silent-after-deadline",4500);
    await rec.stop();
    await check("SELECT count(*) FROM otterpost.sms_outbox","0");
    await check("SELECT status FROM otto.private_checks","superseded");
    await rec.start(desk,"03-closed-case","summary");
    await rec.still("cancelled-no-receipt",4100);
    await rec.stop();
  }
  await check("SELECT count(*) FROM application.relay WHERE envelope->>'event_type'='followup.due'","0");
}

async function vendor() {
  await rec.start(alex,"01-first-attempt");
  await rec.still("monday-out-for-delivery");
  await failed(1);
  await rec.still("first-attempt-failed");
  await rec.stop();
  await rec.start(desk,"02-first-redelivery");
  await claim();
  await complete("Depot verified the blue gate on Mill Lane.");
  await rec.stop();
  await customer("03-tuesday-confirmed","tuesday-booked");
  await act(/Next morning review/);
  for(let i=1;i<=13;i++) {
    const next = new Date(Date.UTC(2026,11,22,8,i*5)).toISOString().slice(11,16);
    await button(control,"Next poll · "+next).click();
  }
  await visible(alex.getByText(/22 Dec · 09:05 London/).first());
  await rec.start(alex,"04-second-attempt");
  await rec.still("tuesday-out-for-delivery");
  await failed(2);
  await rec.still("second-attempt-failed");
  await rec.stop();
  const old=scene==="04a";
  await check("SELECT string_agg(status,',' ORDER BY arrival) FROM otto.inbox WHERE event_type='courier.scan'",
    old?"processed,superseded":"processed,processed");
  if(old) {
    await rec.start(desk,"05-takeover","blocked");
    await visible(desk.getByText(/Confirm the previous booking/));
    await rec.still("otto-blocked");
    await rec.click(d("Take ownership"));
    await visible(d("Return to Otto"));
    await expect(d("Request depot call")).toHaveCount(0);
    await rec.still("dispatch-blocked",4500);
    await rec.stop();
    const session=await (await desk.request.get("/api/session")).json();
    const parcel=await (await desk.request.get("/api/dispatch/parcels/OP-1047")).json();
    expect(parcel.owner).toBe("operator");
    const response=await desk.request.post("/api/v1/cases/OP-1047/actions",{
      headers:{"X-CSRF-Token":session.csrf},data:{action:"assist",request_id:crypto.randomUUID(),expected_version:parcel.control_version}
    });
    expect(response.status()).toBe(409);
  } else {
    await rec.start(desk,"05-second-redelivery");
    await claim();
    await complete("Depot verified the staffed west entrance on Mill Lane.",2);
    await rec.stop();
    await visible(alex.getByText("Expected 23 Dec by 12:00"));
    await customer("06-wednesday-confirmed","wednesday-booked");
  }
  await check("SELECT count(*) FROM otterpost.courier_receipts",old?"1":"2");
}

async function main() {
  const scenarios={"01":parcel,"02":offline,"03a":restricted,"03b":restricted,"04a":vendor,"04b":vendor};
  if (!scenarios[scene]) throw Error("Unknown scene");
  expect(await compose("port","bff","8000")).toBe("127.0.0.1:"+env.OTTERPOST_PORT);
  const images={};
  for(const service of ["backend","partner","bff","otto"]) {
    images[service]=await docker("inspect","--format","{{.Image}}",await compose("ps","-q",service));
  }
  expect(images.backend).toBe(images.partner);
  console.log("Starting",scene,images);
  await compose("run","--rm","--no-deps","migrate","/db/reset-demo.sql");
  await check("SELECT excluded FROM otterpost.subscriptions","{"+env.EXCLUDED_EVENTS+"}");
  [alex,desk,control]=await Promise.all([portal(browser,"alex"),portal(browser,"dispatch"),portal(browser,"dispatch",true)]);
  await scenarios[scene]();
  const evidence={images,excluded:env.EXCLUDED_EVENTS,summary:JSON.parse(await sql(`SELECT json_build_object(
    'sms_receipts',(SELECT count(simulated_receipt) FROM otterpost.sms_outbox),
    'courier_receipts',(SELECT count(*) FROM otterpost.courier_receipts),
    'upstream_due',(SELECT count(*) FROM application.relay WHERE envelope->>'event_type'='followup.due'),
    'wakeups',(SELECT json_agg(source) FROM otto.inbox WHERE event_type='followup.due'),
    'private_checks',(SELECT json_agg(status) FROM otto.private_checks),
    'paid_calls',(SELECT count(*) FROM otto.inference_calls))`))};
  expect(evidence.summary.paid_calls).toBe(0);
  await rec.finish(evidence);
  console.log("Complete",scene,evidence.summary);
}

try { await main(); }
catch (error) {
  if (rec.tab && !rec.tab.isClosed()) await rec.tab.screenshot({path:join(rec.temp,"diagnostic.png")}).catch(()=>{});
  throw error;
} finally { await browser.close(); }
