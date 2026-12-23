from pathlib import Path
import wave,csv
import numpy as np
base=Path(__file__).resolve().parents[1]
(base/'work').mkdir(exist_ok=True)
sr=48000
def sound(length):
 f=next((base/'audio').glob(f'*-{length}s-*.wav'))
 with wave.open(str(f)) as w:
  assert w.getnchannels()==2 and w.getsampwidth()==2 and w.getframerate()==sr
  return np.frombuffer(w.readframes(w.getnframes()),'<i2').astype('float32').reshape(-1,2)/32768
def ix(x):return round(sr*x)
music=sound(69);keys=sound(12);tones=sound(7)
# Reprise two bars before the original cadence to hit the last line of the film.
out=music.copy()
out[ix(62):]=music[ix(58):ix(65)]
x=np.linspace(0,1,ix(.05))[:,None]
out[ix(61.95):ix(62)]=music[ix(61.95):ix(62)]*(1-x)+x*music[ix(57.95):ix(58)]
out[-ix(.24):]*=np.linspace(1,0,ix(.24))[:,None]
sfx=np.zeros_like(out)
cues=[]
gain=np.ones(len(music),dtype=np.float32)
def dip(t,end,level,att=.09,rel=.23):
 a,b,c,d=[ix(v) for v in [t-att,t,end,end+rel]]
 gain[a:b]*=np.linspace(1,level,b-a);gain[b:c]*=level;gain[c:d]*=np.linspace(level,1,d-c)
def add(at,source,offset,duration,peak,label,pan=0):
 start=ix(at-.005)
 seg=source[ix(offset-.005):ix(offset+duration)].copy()
 seg*=peak/max(abs(seg).max(),.001)
 seg[:120]*=np.linspace(0,1,120)[:,None];seg[-440:]*=np.linspace(1,0,440)[:,None]
 seg*=np.array([1-pan,1+pan])
 sfx[start:start+len(seg)]+=seg
 cues.append([round(at,3),round(at*30),label])
for i,(at,what) in enumerate([(5.27,'Request delay text'),(19.71,'Link SMS'),(26.51,'Take ownership'),(31.28,'Send as Dispatch'),(51.94,'Take over on Logistics 12'),(61.63,'Return depot finding')]):
 add(at,keys,[.264,1.323,2.335][i%3],.14,.42,what,.06)
 dip(at,at+.08,.79)
for j,(at,lab) in enumerate([(8.64,'Handset notification'),(39.06,'Scheduled check sends SMS'),(62.47,'Redelivery confirmation')]):
 add(at,tones,.514 if j<2 else 4.555,1.75,[.23,.138,.21][j],lab)
 dip(at,at+.66,.53 if j!=1 else .68,.11,.42)
add(16.10,tones,2.627,.74,.31,'Phone reply sent')
dip(16.08,16.46,.59)
add(20.14,keys,10.496,.17,.214,'Otto response appears')
phone=[228,240,252,259,266,274,282,291,303,310,316,321,327,334,339,346,362,375,382,388,393,401,407,413,424,439,447,453,457,463,468,481,493,501]
for j,n in enumerate(phone):
 at=11.5+(n/30-7.05)*4.6/11.55
 if j in [4,9,14,19,23,27,30]:continue
 add(at,keys,[7.465,7.868,8.346,8.685,9.146,9.784,10.004][j%7],.077,.135+.018*(j%4),'Phone key',.035)
dip(11.62,15.5,.74)
for j,n in enumerate([669,674,679,686,691,695,702,708,715,719,726,731,738,743,750,757,762,769,773,778,785,790]):
 at=28.4+(n/30-22.17)*2.05/4.43
 add(at,keys,[3.733,3.872,4.023,4.183,5.003,5.144,5.314,5.643][j%8],.067,.21+.026*((j*5)%4),'Keyboard',-.04)
dip(28.44,30.40,.76)
mix=out*gain[:,None]+sfx
def save(name,x):
 with wave.open(str(base/'work'/name),'wb') as w:
  w.setparams((2,2,sr,0,'NONE','NONE'))
  print(name, x.shape,np.max(abs(x)))
  w.writeframes((np.clip(x,-1,1)*32767).astype('<i2').tobytes())
save('score-edit.wav',out*gain[:,None]);save('effects.wav',sfx)
save('rough.wav',mix)
with open(base/'edit'/'sound-cues.csv','w',newline='') as f:
 w=csv.writer(f);w.writerow(['Seconds','Frame','Action']);w.writerows(sorted(cues))
