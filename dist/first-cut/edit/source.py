from pathlib import Path
import subprocess, numpy as np
base=Path(__file__).resolve().parents[1]
(base/'work').mkdir(exist_ok=True)
d=base.parent
specs=dict(opt="live-sms/media/scene-01-live/clips/01-live-opt-in.mp4",link="live-sms/media/scene-01-reply/clips/02-link-phone-reply.mp4",phone="live-sms/handset/Scene-1-phone.mp4",off="recording/02/clips/02-otto-offline.mp4",missing="recording/03a/clips/04-private-check.mp4",early="recording/03b/clips/02-one-minute-early.mp4",second="recording/04a/clips/04-second-attempt.mp4",take="recording/04a/clips/05-takeover.mp4",fix="recording/04b/clips/05-second-redelivery.mp4")
def cmd(name):
 return ['ffmpeg','-v','error','-threads','2','-i',str(d/specs[name])]
if __name__=='__main__':
 for key in specs:
  p=subprocess.Popen(cmd(key)+['-vf','scale=480:270:flags=area','-pix_fmt','rgb24','-threads','2','-f','rawvideo','-'],stdout=subprocess.PIPE)
  diffs=[];points=[];prev=None
  while True:
   raw=p.stdout.read(480*270*3)
   if not raw:break
   a=np.frombuffer(raw,np.uint8).reshape(270,480,3).astype('int16')
   if prev is not None:
    delta=abs(a-prev).max(axis=2)
    y,x=np.where(delta>42)
    diffs.append(len(y))
    if len(y)>0:points.append((len(diffs),len(y),round(np.median(x)*4),round(np.median(y)*4)))
   prev=a
  p.wait()
  data=sorted(sorted(points,key=lambda r:-r[1])[:18])
  print(key,[(round(n/30,2),a,x,y) for n,a,x,y in data],flush=True)
  np.savetxt(base/'work'/(key+'.txt'),points,fmt='%d')
