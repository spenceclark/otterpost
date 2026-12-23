from timeline import full,social,typing
import numpy as np
import wave, csv, subprocess, json
from pathlib import Path
base=Path(__file__).resolve().parents[1]
work=base/'work'
sr=48000
def ix(s):return round(s*sr)
def source(n):
    name=next((base.parent/'first-cut/audio').glob(f'*-{n}s-*.wav'))
    with wave.open(str(name)) as f:
        assert f.getframerate()==sr and f.getnchannels()==2
        return np.frombuffer(f.readframes(f.getnframes()),'<i2').reshape(-1,2).astype('float32')/32768
music,keys,tones=map(source,[69,12,7])
def mix(t,prefix):
    isFull=prefix=='f'
    score=music[:ix(t[-1])].copy()
    # Reuse the resolved chord, cutting on the original 120 bpm downbeat.
    cut,start=(62,58) if isFull else (40,60)
    score[ix(cut):]=music[ix(start):ix(65)]
    x=np.linspace(0,1,ix(.05))[:,None]
    score[ix(cut-.05):ix(cut)]=music[ix(cut-.05):ix(cut)]*(1-x)+x*music[ix(start-.05):ix(start)]
    score[-ix(.24):]*=np.linspace(1,0,ix(.24))[:,None]
    gain=np.ones(len(score),dtype='float32')
    fx=np.zeros_like(score)
    cues=[]
    def dip(begin,end,level,attack=.09,release=.23):
        a,b,c,d=[ix(v) for v in [begin-attack,begin,end,end+release]]
        gain[a:b]*=np.linspace(1,level,b-a)
        gain[b:c]*=level
        gain[c:d]*=np.linspace(level,1,d-c)
    def cue(at,src,offset,duration,level,label,pan=0):
        pos=ix(at-.005)
        seg=src[ix(offset-.005):ix(offset+duration)].copy()
        seg*=level/np.max(abs(seg))
        seg[:120]*=np.linspace(0,1,120)[:,None]
        seg[-440:]*=np.linspace(1,0,440)[:,None]
        seg*=np.array([1-pan,1+pan])
        fx[pos:pos+len(seg)]+=seg
        cues.append([round(at,3),round(at*30),label])
    clicks=[(t[1]+1.97,'Request text'),(t[5]+(1.21 if isFull else 1.28),'Link SMS'),(t[8]+(t[9]-t[8])*2.02/4.55,'Take ownership'),(t[9]+2.88,'Send as Dispatch')]
    if isFull:clicks+=[(t[17]+1.16,'Dispatch takeover'),(t[20]+1.33,'Return depot finding')]
    for j,(at,label) in enumerate(clicks):
        cue(at,keys,[.264,1.323,2.335][j%3],.14,.42,label,.06)
        dip(at,at+.08,.79)
    alerts=[(t[2]+.64,'Live SMS'),(t[12]+1.46,'Scheduled check')]
    if isFull:alerts.append((t[21]+.17,'Booking confirmed'))
    for j,(at,label) in enumerate(alerts):
        cue(at,tones,.514 if j<2 else 4.555,1.75,[.23,.138,.21][j],label)
        dip(at,at+.66,.53 if j!=1 else .68,.11,.42)
    cue(t[4],tones,2.627,.74,.31,'Phone reply')
    dip(t[4]-.02,t[4]+.36,.59)
    cue(t[6]+.04,keys,10.496,.17,.214,'Otto reply')
    # Accents follow visible keystrokes with the new retiming.
    for j,n in enumerate([228,240,252,269,282,297,310,321,334,346,362,375,388,404,418,439,453,466,481,501]):
        at=t[3]+np.interp(n/30,*zip(*[(b,a) for a,b in typing]))
        cue(at,keys,[7.465,7.868,8.346,8.685,9.146,9.784,10.004][j%7],.066,.131+.017*(j%4),'Phone key',.035)
    dip(t[3]+.02,t[4]-.4,.74)
    for j,n in enumerate([669,674,679,686,691,695,702,708,715,719,726,731,738,743,750,757,762,769,773,778,785,790]):
        at=t[9]+(n/30-22.17)*2.05/4.43
        cue(at,keys,[3.733,3.872,4.023,4.183,5.003,5.144,5.314,5.643][j%8],.067,.21+.026*((j*5)%4),'Keyboard',-.04)
    dip(t[9]+.04,t[9]+2.0,.76)
    with (base/f'edit/{prefix}-cues.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['Seconds','Frame','Action']);w.writerows(sorted(cues))
    out=score*gain[:,None]+fx
    assert np.max(abs(out))<.68
    with wave.open(str(work/f'{prefix}-mix.wav'),'wb') as f:
        f.setparams((2,2,sr,0,'NONE','NONE'))
        f.writeframes((out*32767).astype('<i2').tobytes())
def export(t,prefix,tag):
    mix(t,prefix)
    shots=[f'{prefix}{i:02}.mp4' for i in range(len(t)-1)]
    reel=work/f'{prefix}-reel.txt'
    reel.write_text(''.join("file "+s+"\n" for s in shots))
    out=base/f'OtterPost-{tag}.mp4'
    subprocess.run(['ffmpeg','-y','-v','error','-f','concat','-safe','0','-i',str(reel),'-i',str(work/f'{prefix}-mix.wav'),'-map','0:v:0','-map','1:a:0','-c:v','copy','-c:a','aac','-af','volume=2.9dB','-b:a','256k','-ar','48000','-metadata','title=OtterPost | Meet Otto','-movflags','+faststart',str(out)],check=True)
    v,a=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(out)]))['streams']
    assert int(v['nb_frames'])==t[-1]*30 and v['r_frame_rate']=='30/1'
    assert abs(float(a['duration'])-t[-1])<.02
    print(out.name,v['width'],v['height'],v['nb_frames'],a['duration'],out.stat().st_size)
if __name__=='__main__':
    export(full,'f','Full-69s')
    export(social,'s','Social-45s')
