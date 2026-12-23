"""Second cut. Read existing first-cut assets, write only to second-cut/work."""
from pathlib import Path
import sys
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root.parent/'first-cut'/'edit'))
from scenes import scene as original, cuts as old
from cut import *
from timeline import full,social,typing
work=root/'work'
work.mkdir(exist_ok=True)
# Keep moving crops from filling the mask cache with single-use sizes.
mround=lru_cache(maxsize=4)(mask.__wrapped__)
def cue(im,x,y,t):
    u=ease(t/.33)
    if t<0:return
    x=round(x-43*(1-u))
    dr=ImageDraw.Draw(im)
    for i in range(2):
        l=x+34*i; dr.polygon([(l,y),(l,y+43),(l+31,y+21)],fill=orange if t>.095*i else teal)
    text(im,(x+87,y-1),'Fast-forward to 20:30',51,amber,'s')
def phone_frame(i,t):
    if i==2:
        # Frame below the status bar while the banner slides in.
        return live('phone',1.18+t),(0,164,1920,1074)
    if i==3:
        pos=np.interp(t,*zip(*typing))
        return live('phone',pos),(0,0,1920,1080)
    pos=18.6+t
    src=live('phone',pos)
    # Track the top edge of the first bubble during the send animation.
    n=round(pos*30)-567
    if n>=0:
        edge=[52,190,300,370,392][min(n,4)]
        out=Image.new('RGB',src.size,'black')
        out.paste(src.crop((0,edge,1920,1080)),(0,edge))
        src=out
    return src,(0,0,1920,1080)
@lru_cache(None)
def chapter():
    im=new(orange);dr=ImageDraw.Draw(im)
    for i in range(4):
        r=265+i*92
        dr.ellipse((1480-r,540-r,1480+r,540+r),outline='#FFAE69',width=5)
    ball(dr,1480,540,307,cream)
    route(im,[(945,1110),(738,622),(1280,728),(1260,589)],dark,7,20,17)
    marker(im,1262,544,31,dark,cream)
    chap(im,'04','NEW SCENARIO',dark,cream)
    for j in range(4):
        dr.rounded_rectangle((104+j*62,971,152+j*62,979),4,fill=dark if j==3 else cream)
    return im
def warning(t):
    # Owner, prior receipt and warning stay visible as Dispatch takes over.
    # Then enlarge that exact warning from the matched 4K still of the same take.
    background=bg('deep').copy()
    chap(background,'04','LOGISTICS 12',cream,orange)
    progress(background,4,True)
    a=background.copy()
    lines(a,108,288,['Dispatch','tries too.'],113,cream,mx=720,t=t)
    lines(a,111,570,['Same parcel.','Same problem.'],46,pale,'m',705,1.28,t)
    if t<2.18:
        frame(a,live('take',4.59+t*1.3),(512,258,1213,1030),(1340,535),832,t)
        return a
    u=sm((t-2.18)/.52)
    b=background.copy()
    text(b,(105,268),'Same parcel. Same problem.',105,cream,maxw=1690)
    if u<.28:
        im=Image.blend(a,background,sm(u/.28))
    else:
        im=Image.blend(background,b,sm((u-.58)/.42))
    source=shot('04a11')
    # A moving crop with a fixed aspect for every pixel of the receipt.
    def slope(start,end):return start+(end-start)*u
    w=round(slope(832,1600));h=round(slope(916,180))
    x=round(slope(924,160));y=round(slope(77,515))
    left,right=slope(512,534),slope(1213,1187)
    bottom=slope(1030,1005)
    rect=(left,bottom-h*(right-left)/w,right,bottom)
    pic=source.resize((w,h),Image.Resampling.LANCZOS,box=tuple(2*j for j in rect))
    dr=ImageDraw.Draw(im)
    inset=round(48*u)
    dr.rounded_rectangle((x-inset,y-inset,x+w+inset,y+h+inset),radius=34,fill='white')
    im.paste(pic,(x,y),mround(w,h,30))
    if t>2.70:
        dr=ImageDraw.Draw(im)
        dr.rounded_rectangle((140,520,153,520+round(169*ease((t-2.70)/.2))),6,fill=orange)
    return im
def wide(i,t):
    D=full[i+1]-full[i]
    if i==0:
        im=bg('start').copy()
        text(im,(94,365+22*(1-ease(t/.38))),'Meet Otto.',178,dark,'b',maxw=930)
        lines(im,111,610,["An AI delivery assistant","with a promise to keep."],64,dark,'m',844,1.19,t)
        marks(im,114,905,'#ED702C')
        put(im,art(2,826),1071+210*(1-ease(t/.52)),119+7*cos(t*2.2))
        return im
    if i==1:
        im=original(1,t)
        cue(im,110,807,t-3.45)
        return im
    if i in (2,3,4):
        im=bg('phone').copy()
        src,crop=phone_frame(i,t)
        if i==2:
            text(im,(962,45),'20:30   /   CASE TIME',41,amber,'s','m')
        frame(im,src,crop,(960,576),1552,10,r=42)
        return im
    if i==14:
        im=chapter().copy()
        lines(im,102,352,["The vendor","strikes back."],147,dark,mx=1030,t=t)
        put(im,art(2,526),1255+round(108*(1-ease(t/.38))),269)
        return im
    if i==15:
        im=bg('deep').copy()
        lead(im,'04','LOGISTICS 12',["Monday’s","delivery fails."],["Otto books a new slot","for Tuesday."],t,True,742,110,288)
        frame(im,shot('04a07'),(130,182,887,598),(1362,523),913,t,z=1+.019*sm(t/D))
        return im
    if i==17:return warning(t)
    k=i if i<14 else i-1
    return original(k,t)
