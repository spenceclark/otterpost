import { expect } from "@playwright/test";
import { execFile, execFileSync } from "node:child_process";
import { mkdirSync, writeFileSync } from "node:fs";
import { resolve, join } from "node:path";
import { fileURLToPath } from "node:url";
import { promisify } from "node:util";

const run = promisify(execFile);
const style = fileURLToPath(new URL("./clean.css", import.meta.url));
export const delay = ms => new Promise(resolve => setTimeout(resolve, ms));
export const visible = el => expect(el).toBeVisible({ timeout: 20000 });
export const button = (tab, name) => tab.getByRole("button", { name, exact: typeof name === "string" });

export async function portal(browser, user, raw = false) {
  const desk = user === "dispatch";
  const width = raw ? 1440 : 1920;
  const tab = await browser.newPage({
    viewport: { width, height: width * 9 / 16 }, deviceScaleFactor: raw ? 1 : 3840 / width,
    baseURL: process.env.OTTERPOST_URL, locale: "en-GB", timezoneId: "Europe/London",
  });
  await tab.goto(desk ? "/dispatch" : "/");
  await tab.getByLabel("Username").fill(user);
  await tab.getByLabel("Password").fill({ dispatch: "mill-lane", alex: "blue-gate", sam: "river-bank" }[user]);
  await button(tab,"Sign in").click();
  await visible(tab.locator(".account"));
  await expect(tab.locator(".demo")).toContainText("Simulated SMS");
  await expect(tab.locator(".demo")).toContainText("Scripted demo");
  if (raw) return tab;
  await tab.addStyleTag({ path: style });
  await tab.addStyleTag({ content: "#root { zoom:" + (desk ? 1.25 : 1.5) + " }" });
  await tab.evaluate(async () => {
    await document.fonts.ready;
    await Promise.all([...document.images].map(image => image.decode()));
    const pointer = document.createElement("div");
    pointer.id = "take-pointer";
    pointer.innerHTML = '<svg width="20" height="26" viewBox="0 0 20 26"><path fill="#063c42" stroke="white" stroke-width="1.7" stroke-linejoin="round" d="M1 1L2 21L7 16L11 24L15 22L11 14L18 14Z"/></svg>';
    document.body.append(pointer);
    // Suppress simulator-only clock log entries without altering case activity.
    function filter() {
      for (const author of document.querySelectorAll(".activity .byline strong")) {
        if (author.textContent === "Simulator") author.closest("li").setAttribute("data-fixture", "");
      }
    }
    new MutationObserver(filter).observe(document.querySelector("main"), {childList:true, subtree:true});
    filter();
    const log = document.querySelector(".conversation ol");
    if (log) log.scrollTop = log.scrollHeight;
  });
  await delay(450);
  return tab;
}

export class Recorder {
  constructor(scene, root) {
    this.path = resolve(root, scene);
    this.temp = resolve(root, "../frames", scene);
    mkdirSync(join(this.path, "stills"), {recursive:true});
    mkdirSync(join(this.path, "clips"), {recursive:true});
    this.shots = [];
    this.clips = [];
    this.jobs = [];
    this.order = 0;
  }

  async start(tab, name, frame="main") {
    if (this.live) throw Error("Finish the previous shot first");
    this.live = true;
    this.tab = tab;
    await tab.bringToFront();
    await tab.evaluate(frame => {
      document.body.dataset.frame = frame;
      window.scrollTo(0,0);
      document.activeElement?.blur();
    },frame);
    await this.rest();
    await tab.mouse.move(1,1);
    await delay(450);
    this.clip = name;
    this.frames = [];
    this.folder = join(this.temp, name);
    mkdirSync(this.folder,{recursive:true});
    this.cdp = await tab.context().newCDPSession(tab);
    const cdp = this.cdp;
    const frames = this.frames, folder = this.folder;
    cdp.on("Page.screencastFrame", ({data,metadata,sessionId}) => {
      cdp.send("Page.screencastFrameAck",{sessionId}).catch(()=>{});
      const file = String(frames.length).padStart(5,"0") + ".jpg";
      writeFileSync(join(folder,file),Buffer.from(data,"base64"));
      frames.push({file,at:metadata.timestamp});
    });
    await cdp.send("Page.startScreencast",{format:"jpeg",quality:97,maxWidth:1920,maxHeight:1080,everyNthFrame:1});
    await expect.poll(()=>frames.length).toBeGreaterThan(0);
    console.log("Recording", name);
    await delay(620);
  }

  async still(name,hold = 2700) {
    await this.rest();
    await delay(540);
    const tab = this.tab;
    await expect(tab.locator('.controls:visible,.phone:visible,.demo:visible,[role="alert"]:visible')).toHaveCount(0);
    await expect(button(tab,"Replay case events")).toBeHidden();
    const file = String(++this.order).padStart(2,"0")+"-"+name+".png";
    const bytes = await tab.screenshot({path:join(this.path,"stills",file),scale:"device", caret:"hide"});
    if (bytes.readUInt32BE(16)!==3840 || bytes.readUInt32BE(20)!==2160) throw Error("Unexpected still resolution");
    this.shots.push({file,clip:this.clip,at:+(Date.now()/1000-this.frames[0].at).toFixed(2)});
    console.log("Saved",file);
    await delay(hold);
  }

  async rest() {
    await this.tab.evaluate(()=>{
      document.getElementById("take-pointer").style.opacity=0;
      document.activeElement?.blur();
    });
    await this.tab.mouse.move(1,1);
  }

  async click(locator) {
    await visible(locator);
    await expect(locator).toBeEnabled({timeout:15000});
    const b = await locator.boundingBox();
    const {width,height} = this.tab.viewportSize();
    if (b.y<0 || b.y+b.height>height) throw Error("Control outside framing: "+locator+" "+JSON.stringify(b));
    const x = Math.round(b.x+b.width*(b.width > 180 ? .68 : .57)), y = Math.round(b.y+b.height*.61);
    await delay(800);
    await this.tab.evaluate(async ({x,y,width})=>{
      const pointer=document.getElementById("take-pointer");
      pointer.classList.remove("down");
      pointer.style.opacity=1;
      const originX = Math.min(x+120,width-35);
      const originY = y>140?y-83:y+83;
      const end="translate("+x+"px,"+y+"px)";
      pointer.style.transform=end;
      await pointer.animate([{transform:"translate("+originX+"px,"+originY+"px)"},{transform:end}],
        {duration:720,easing:"cubic-bezier(.34,.05,.25,1)"}).finished;
    },{x,y,width});
    await this.tab.mouse.move(x,y);
    await delay(220);
    await this.tab.evaluate(()=>document.getElementById("take-pointer").classList.add("down"));
    await this.tab.mouse.click(x,y,{delay:100});
    await delay(600);
    await this.tab.evaluate(()=>document.getElementById("take-pointer").style.opacity=0);
    await this.tab.mouse.move(1,1);
  }

  async type(locator, text) {
    await this.click(locator);
    await locator.pressSequentially(text,{delay:65});
    await delay(1400);
  }

  async stop() {
    await delay(600);
    const end = Date.now()/1000;
    await this.cdp.send("Page.stopScreencast");
    await this.cdp.detach();
    this.live = false;
    const frames = this.frames.filter(f=>f.at<=end), folder=this.folder;
    const duration = end-frames[0].at;
    if (duration<3 || duration>180) throw Error("Check screencast timing: "+duration);
    const list = frames.map(({file,at},i) => "file "+file+"\noption framerate 1000\nduration "+
      Math.max(.001,(frames[i+1]?.at??end)-at).toFixed(4)).join("\n");
    writeFileSync(join(folder,"frames.txt"),list+"\nfile "+frames.at(-1).file+"\noption framerate 1000\n");
    const file = this.clip+".mp4";
    this.clips.push({file,duration:+duration.toFixed(2),frames:frames.length});
    console.log("Encoding",file,frames.length,duration.toFixed(2));
    const job = run("ffmpeg",["-loglevel","error","-nostdin","-y","-f","concat","-safe","0","-i","frames.txt",
      "-vf","scale=1920:1080:flags=lanczos:out_range=tv:out_color_matrix=bt709,format=yuv420p,fps=30,setsar=1",
      "-an","-frames:v",String(Math.round(duration*30)),"-c:v","libx264","-threads","4","-preset","veryfast","-crf","14","-g","30","-colorspace","bt709",
      "-color_primaries","bt709","-color_trc","bt709","-movflags","+faststart",join(this.path,"clips",file)],
      {cwd:folder,windowsHide:true}).catch(error=>({error}));
    this.jobs.push(job);
  }

  async finish(evidence) {
    for(const job of this.jobs) {
      const result = await job;
      if (result.error) throw result.error;
    }
    for(const clip of this.clips) {
      const probe=JSON.parse(execFileSync("ffprobe",["-v","error","-show_streams","-of","json",join(this.path,"clips",clip.file)]));
      const [stream]=probe.streams;
      if(stream.width!==1920 || stream.height!==1080 || stream.codec_name!=="h264" ||
        Math.abs(Number(stream.duration)-clip.duration)>.15) throw Error("Check encoding: "+clip.file);
    }
    writeFileSync(join(this.path,"take.json"), JSON.stringify({clips:this.clips,stills:this.shots,evidence},null,2)+"\n");
  }
}
