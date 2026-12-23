import sys
from video import *
from PIL import Image
if sys.argv[1]=='social':
    from feed import portrait
    func,edl,dimensions,prefix=portrait,social,(1080,1350),'s'
else:
    func,edl,dimensions,prefix=wide,full,(1920,1080),'f'
def render(i):
    size='%dx%d'%dimensions
    enc=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',size,'-r','30','-i','-','-an','-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p','-c:v','libx264','-crf','13','-preset','veryfast','-threads','5','-g','30','-colorspace','bt709','-color_trc','bt709','-color_primaries','bt709',str(work/f'{prefix}{i:02}.mp4')],stdin=subprocess.PIPE)
    for n in range(round(30*(edl[i+1]-edl[i]))):
        im=func(i,n/30)
        assert im.size==dimensions
        enc.stdin.write(im.tobytes())
    enc.stdin.close()
    assert not enc.wait()
    print(prefix,i,flush=True)
if 'board' in sys.argv:
    cells=(345,432) if prefix=='s' else (467,263)
    cols=5 if prefix=='s' else 4
    board=Image.new('RGB',(cols*cells[0],math.ceil((len(edl)-1)/cols)*cells[1]),'#303030')
    for i in range(len(edl)-1):
        q=.88 if i in [1,17] else .74
        im=func(i,(edl[i+1]-edl[i])*q)
        board.paste(im.resize((cells[0]-4,cells[1]-4),Image.Resampling.LANCZOS),((i%cols)*cells[0],(i//cols)*cells[1]))
    board.save(work/(prefix+'-board.jpg'),quality=95)
else:
    for i in (map(int,sys.argv[2:]) if len(sys.argv)>2 else range(len(edl)-1)):render(i)
reader.close()
