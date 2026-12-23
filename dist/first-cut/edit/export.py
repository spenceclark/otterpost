from scenes import *
import json
files=sorted(work.glob('[0-9][0-9].mp4'))
assert len(files)==len(cuts)-1
(work/'reel.txt').write_text(''.join('file '+p.name+'\n' for p in files))
out=base/'OtterPost-First-Cut.mp4'
subprocess.run(['ffmpeg','-y','-v','error','-f','concat','-safe','0','-i',str(work/'reel.txt'),'-i',str(work/'rough.wav'),'-map','0:v:0','-map','1:a:0','-c:v','copy','-c:a','aac','-af','volume=2.9dB','-b:a','256k','-ar','48000','-metadata','title=OtterPost | Meet Otto','-movflags','+faststart',str(out)],check=True)
print(out.stat().st_size)
info=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(out)]))
v,a=info['streams']
for s in [v,a]:print(s['codec_name'],s['duration'],s['nb_frames'])
assert int(v['nb_frames'])==2070 and v['r_frame_rate']=='30/1'
assert abs(float(a['duration'])-69)<.03
