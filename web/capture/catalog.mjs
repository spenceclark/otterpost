// Build an offline editor's index from the actual takes. No network requests.
import { readFileSync, writeFileSync, mkdirSync, readdirSync, statSync } from "node:fs";
import { resolve, join } from "node:path";
import { execFileSync } from "node:child_process";
import assert from "node:assert/strict";

// Optional full decode and visual check for captures taken during a pending update.
// Compare luminance at reduced size to tolerate codec noise and colour conversion.
const verify = process.argv.includes("--verify");
function sample(path, at) {
  const seek = at === undefined ? [] : ["-ss",String(at)];
  const pixels = execFileSync("ffmpeg",["-loglevel","error","-threads","2",...seek,"-i",path,
    "-frames:v","1","-vf","scale=320:180:flags=area","-pix_fmt","gray","-f","rawvideo","-"],{windowsHide:true});
  assert.equal(pixels.length,320*180);
  return pixels;
}

function compareCue(video, at, still) {
  const frame = sample(video, at);
  const original = sample(still);
  let changed = 0;
  for (let i=0; i<frame.length; i++) {
    if (Math.abs(frame[i]-original[i]) > 20) changed++;
  }
  assert(changed/frame.length < .0025, "Review the still against the video at "+at+"s: "+still);
}

const base = resolve(process.env.OTTERPOST_TAKES_DIR ?? "dist/recording");
const temp = join(base, "previews");
mkdirSync(temp, {recursive:true});
const titles = {
  "01":"Where’s my parcel?", "02":"What happens when Otto goes away?",
  "03a":"The webhook we didn’t get", "03b":"One minute early",
  "04a":"When the vendor has a bug", "04b":"The same parcel on 12.1",
};
const context = {
  "01":"Alex closes the page. A replacement worker keeps the promise. Sam gets an answer while Alex’s case waits for the depot.",
  "02":"Dispatch takes ownership while Otto is offline. The parcel arrives at 18:29. Restart and replay leave the human in charge.",
  "03a":"The subscription omits the deadline event. The private check still wakes Otto. Look for one simulated text at 18:30.",
  "03b":"Repeat with the same subscription. Delivery at 18:29 cancels the text. The 18:31 shot shows the closed conversation.",
  "04a":"The Tuesday attempt fails. The old confirmation blocks both Otto and Dispatch. Cut to the supplier intertitles after the takeover.",
  "04b":"The new failure opens another depot call. Fresh evidence leads to a second courier receipt and Wednesday’s confirmation.",
};
// Clips, stills, simulated texts and courier bookings in the shot list.
const expected = {
  "01":[9,18,1,1], "02":[4,11,0,0], "03a":[5,13,1,0],
  "03b":[3,6,0,0], "04a":[5,11,0,1], "04b":[6,14,0,2],
};
const pretty = name => name.replace(/^\d+-/,"").replace(/\.(png|mp4)$/,"").replaceAll("-"," ")
  .replace(/\b(alex|sam|otto|dispatch|tuesday|wednesday|monday)\b/g,x=>x[0].toUpperCase()+x.slice(1))
  .replace(/\bsms\b/g,"SMS").replace(/\b18(\d\d)\b/g,"18:$1").replace(/^./,x=>x.toUpperCase());
const csv=[["Scene","Title","Logistics","Clip","Duration seconds","Still","Still cue seconds"]];
let total=0, nvideo=0, nstills=0;
const evidence={};
const sections=[];
const nav=[];
for(const [scene,title] of Object.entries(titles)){
  const path=join(base,scene);
  const {clips,stills,evidence:meta}=JSON.parse(readFileSync(join(path,"take.json")));
  const vendor=scene==="04b"?"12.1":"12";
  const release=JSON.parse(readFileSync("docs/vendor-"+(vendor==="12"?"":"12.1-")+"release.json"));
  assert.equal(meta.images.backend,release.local_image_id);
  assert.equal(meta.images.backend,meta.images.partner);
  assert.equal(meta.summary.paid_calls,0);
  assert.deepEqual([clips.length,stills.length,meta.summary.sms_receipts,meta.summary.courier_receipts],expected[scene]);
  if(scene.startsWith("03")){
    assert.equal(meta.excluded,"followup.due");
    assert.equal(meta.summary.upstream_due,0);
    if(scene==="03a") assert.deepEqual(meta.summary.wakeups,["scheduler"]);
  }
  evidence[scene]=meta;
  const rows=[];
  const previousCount=nstills;
  for(const [category,entries] of [["clips",clips],["stills",stills]]){
    assert.deepEqual(readdirSync(join(path,category)).sort(),entries.map(e=>e.file).sort());
  }
  const thumbnails={};
  for(const still of stills){
    const src=join(path,"stills",still.file);
    const bytes=readFileSync(src);
    assert.equal(bytes.readUInt32BE(16),3840);
    assert.equal(bytes.readUInt32BE(20),2160);
    const thumb=scene+"-"+still.file.replace(".png",".jpg");
    const dest=join(temp,thumb);
    let exists=false;
    try {exists=statSync(dest).mtimeMs>statSync(src).mtimeMs;} catch {}
    if(!exists) execFileSync("ffmpeg",["-v","error","-y","-i",src,"-vf","scale=640:360:flags=lanczos","-q:v","2",dest],{windowsHide:true});
    thumbnails[still.file]="previews/"+thumb;
  }
  for(const clip of clips){
    const video=scene+"/clips/"+clip.file;
    const probe=JSON.parse(execFileSync("ffprobe",["-v","error","-show_streams","-of","json",join(base,video)],{windowsHide:true}));
    const [v]=probe.streams;
    assert.deepEqual([v.codec_name,v.width,v.height,v.r_frame_rate,v.pix_fmt,probe.streams.length],["h264",1920,1080,"30/1","yuv420p",1]);
    assert(Math.abs(Number(v.duration)-clip.duration)<.15 && clip.duration>=4);
    if (verify) execFileSync("ffmpeg",["-v","error","-xerror","-threads","2","-i",join(base,video),"-f","null","-"],{windowsHide:true});
    const captures=stills.filter(s=>s.clip+".mp4"===clip.file);
    assert(captures.length>0);
    assert(clip.duration-captures.at(-1).at>=2.5,"Check the closing hold in "+video);
    const cards=captures.map(s=>{
      const file=scene+"/stills/"+s.file;
      assert(s.at>=0 && s.at<clip.duration);
      if (verify) compareCue(join(base,video),s.at,join(base,file));
      csv.push([scene,title,vendor,video,clip.duration,file,s.at]);
      return '<a class="shot" href="'+file+'" target="_blank"><img loading="lazy" src="'+thumbnails[s.file]+'" alt=""><span>'+s.file.slice(0,2)+' / '+pretty(s.file)+'</span><small>PNG · '+s.at.toFixed(1)+'s</small></a>';
    });
    rows.push('<article><div class="clip"><button data-src="'+video+'" aria-label="Play '+pretty(clip.file)+'"><img src="'+thumbnails[captures[0].file]+'" alt=""><b>▶</b></button><a href="'+video+'" target="_blank">'+clip.file.slice(0,2)+' / '+pretty(clip.file)+'</a><small>MP4 · '+clip.duration.toFixed(1)+'s</small></div><div class="shots">'+cards.join("")+'</div></article>');
    nvideo++; total+=Number(v.duration); nstills+=captures.length;
  }
  assert.equal(nstills-previousCount,stills.length);
  nav.push('<a href="#s'+scene+'">'+scene.toUpperCase()+'</a>');
  sections.push('<section id="s'+scene+'"><small>SCENE '+scene.toUpperCase()+' &nbsp; / &nbsp; LOGISTICS '+vendor+'</small><h2>'+title+'</h2><p>'+context[scene]+'</p>'+rows.join("")+'</section>');
}
for(const key of ["bff","otto"]) assert.equal(evidence["04a"].images[key],evidence["04b"].images[key]);
writeFileSync(join(base,"shot-list.csv"),"\uFEFF"+csv.map(r=>r.map(x=>'"'+String(x).replaceAll('"','""')+'"').join(",")).join("\r\n")+"\r\n");
const length=Math.floor(total/60)+"m "+Math.floor(total%60)+"s";
const stats=nvideo+" clips · "+length+" · "+nstills+" stills";
console.log(stats);
const html=`<!doctype html><html lang="en-GB"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>OtterPost · Recording selects</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#faf9f4;color:#003f43;font:16px/1.5 'Segoe UI',sans-serif}
header{background:#00474a;color:white;padding:46px 6vw 40px}header p{color:#d6f4ec;margin:8px 0}header strong{color:#ffc58a;letter-spacing:.11em}
h1,h2{margin:8px 0;line-height:1.15;letter-spacing:-.035em}h1{font-size:clamp(30px,5vw,56px)}h2{font-size:32px}
nav{padding:12px 6vw;display:flex;align-items:center;gap:20px;background:white;position:sticky;top:0;border-bottom:1px solid #ddd;z-index:4;flex-wrap:wrap}
a{color:inherit;text-decoration:none;font-weight:650}a:hover{text-decoration:underline}nav a:last-child{margin-left:auto}
main{margin:0 6vw 65px}section{padding:42px 0 8px;scroll-margin-top:48px}section>small{font-weight:700;letter-spacing:.12em;color:#a44b0c}
p{margin:0 0 20px;max-width:810px}article{display:grid;grid-template-columns:30% 1fr;gap:28px;padding:22px 0;border-top:1px solid #cedad6}
.shots{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(200px,100%),1fr));gap:18px;align-content:start}
.shot{max-width:360px;font-size:14px}small{display:block;color:#4c676a;font-weight:400;font-variant-numeric:tabular-nums}
img{display:block;width:100%;border:1px solid #d4ddd9;border-radius:10px;aspect-ratio:16/9;margin:0 0 9px}
button{padding:0;border:0;background:none;position:relative;width:100%;cursor:pointer}button b{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);background:#00474af2;color:white;font-size:18px;border-radius:50%;width:46px;height:46px;display:grid;place-items:center}
button:hover b{background:#e7650f}dialog{border:0;background:#003f43;border-radius:10px;padding:12px;width:min(96vw,1600px)}
dialog::backdrop{background:#001e20cc}video{display:block;width:100%;max-height:78vh}dialog button{color:white;font:inherit;text-align:right;padding:2px 12px 10px}
@media(max-width:740px){article{grid-template-columns:1fr}nav{gap:12px}.shots{grid-template-columns:repeat(2,1fr)}}
</style><header><strong>OTTERPOST &nbsp; / &nbsp; RECORDING SELECTS</strong><h1>${stats}</h1><p>1080p30 · H.264 · Silent &nbsp; / &nbsp; 4K PNG · 3840 × 2160</p><p>Scripted Otto, simulated SMS and synthetic parcels. Select a clip to preview or a still to open the full-resolution original. Times refer to the start of each clip.</p></header>
<nav>${nav.join("")}<a href="shot-list.csv" download>Shot list ↓</a></nav><main>${sections.join("")}</main>
<dialog><button id="close">Close ×</button><video controls playsinline></video></dialog>
<script>const dlg=document.querySelector("dialog"),player=document.querySelector("video");document.querySelectorAll("[data-src]").forEach(b=>b.onclick=()=>{player.src=b.dataset.src;dlg.showModal();player.play()});document.getElementById("close").onclick=()=>dlg.close();dlg.onclose=()=>player.pause()</script></html>`;
writeFileSync(join(base,"index.html"),html);
