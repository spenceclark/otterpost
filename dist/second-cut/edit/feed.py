"""4:5 social composition. No letterboxing or side-cropped desktop panels."""
from video import *
S=(1080,1350)
@lru_cache(None)
def paper(kind):
    color={'paper':cream,'night':dark,'call':black,'out':orange,'intro':cream,'end':cream}[kind]
    p=Image.new('RGB',S,color)
    dr=ImageDraw.Draw(p)
    if kind in ('intro','end'):
        ball(dr,674,951,471,'#FFE0B6')
        route(p,[(-80,1110),(422,464),(640,1341),(1180,920)],'#E1864F',7)
        marker(p,211,864,32,dark,cream)
        put(p,art(4,331),60,54)
        marks(p,888,92,'#EA6D26',.94)
    elif kind=='out':
        for r in range(245,850,78):
            dr.ellipse((540-r,858-r,540+r,858+r),outline='#FFAB69',width=4)
        ball(dr,540,858,262,cream)
        put(p,art(3,402),340,646)
        dr.line((294,1110,790,606),cream,54)
        dr.line((294,1110,790,606),dark,29)
    else:
        ink={'paper':'#F3E7CC','night':'#0D5358','call':'#13464A'}[kind]
        for r in range(240,745,83):
            dr.ellipse((1130-r,1120-r,1130+r,1120+r),outline=ink,width=4)
    return p
def heading(kind,n,label):
    im=paper(kind).copy()
    light=kind in ('paper','out')
    col=dark if light else cream
    chap(im,str(n).zfill(2),label,col,cream if kind=='out' else orange,64,70)
    for j in range(3):
        x=813+j*68
        c=(dark if kind=='out' else orange) if j+1==n else ('#C5D5CD' if light else '#397174')
        ImageDraw.Draw(im).rounded_rectangle((x,92,x+53,102),5,fill=c)
    return im
def title(im,t,strings,color=cream,y=200,size=95):
    return lines(im,65,y,strings,size,color,'b',948,1.04,t)
def note(im,t,strings,y,ink=pale,sz=46):
    return lines(im,69,y,strings,sz,ink,'m',940,1.22,t)
def screen(im,src,rect,y,width=948,anim=10):
    frame(im,src,rect,(540,y),width,anim,r=32)
def portrait(i,t):
    duration=social[i+1]-social[i]
    if i==0:
        im=paper('intro').copy()
        title(im,t,['Meet Otto.'],dark,219,149)
        note(im,t,['An AI delivery assistant','with a promise to keep.'],392,dark,61)
        put(im,art(2,696),287+116*(1-ease(t/.47)),593+6*cos(t*2))
    elif i==1:
        im=heading('night',1,'LIVE SMS')
        title(im,t,['Where’s my parcel?'],y=190)
        note(im,t,['Alex asks for a text if it’s late.'] if t<2.92 else ['Alex closes the tab. Otto keeps watch.'],323)
        screen(im,live('opt',3.85+t*1.16),(179,164,905,803),785,817,t)
        cue(im,70,1204,t-3.45)
    elif i in (2,3,4):
        im=heading('call',1,'LIVE SMS')
        if i==2:
            title(im,t,['20:30.','Still waiting.'],y=234,size=112)
            note(im,t,['Otto’s text arrives.'],522)
        else:
            title(im,t,['Alex texts','back.'],y=231,size=121)
            if i==4:note(im,t,['“Has the courier sent an update?”'],527,amber)
        src,box=phone_frame(i,t)
        screen(im,src,box,909,986)
    elif i==5:
        im=heading('night',1,'LIVE SMS')
        title(im,t,['Three parcels.','One reply.'],y=291,size=123)
        note(im,t,['Which parcel is it about?'],616)
        screen(im,live('link',4.6+t*1.55/duration),(185,149,1136,353),884,973,t)
    elif i==6:
        im=heading('night',1,'LIVE SMS')
        title(im,t,['Back in the chat.'],y=208)
        note(im,t,['Alex links the text.','Otto replies on the web.'],356)
        screen(im,live('link',8.9+t),(906,173,1728,705),859,968,t)
    elif i==7:
        im=heading('out',2,'HANDOVER')
        title(im,t,['What if Otto','goes offline?'],dark,214,119)
    elif i==8:
        im=heading('paper',2,'HANDOVER')
        title(im,t,['Dispatch takes over.'],dark,216)
        note(im,t,['The 18:30 check stays on the case.'],355,dark)
        screen(im,live('off',13.25+t*4.55/duration),(511,145,1214,641),831,936,t)
    elif i==9:
        im=heading('night',2,'HANDOVER')
        title(im,t,['A human','replies.'],y=264,size=116)
        pos=22.17+4.43*t/2.05 if t<2.05 else 30.95+(t-2.05)*1.42
        screen(im,live('off',pos),(513,694,1211,936),810,970)
    elif i==10:
        im=heading('paper',2,'HANDOVER')
        title(im,t,['Otto’s back.'],dark,270,118)
        note(im,t,['Dispatch is still in charge.'],450,dark,54)
        screen(im,shot('0211'),(515,146,1212,505),854,955,t)
    elif i==11:
        im=heading('night',3,'THE DEADLINE')
        title(im,t,['The webhook','we didn’t get.'],y=212,size=107)
        note(im,t,['No deadline alert from Logistics.'],490)
        angle=(.25+sm(t/2.3)*.25)*2*pi
        # Reuse the clock illustration independently of the landscape heading.
        clock=bg('hook').crop((1158,213,1802,857))
        dr=ImageDraw.Draw(clock)
        dr.line((322,322,322+203*cos(angle),322+203*sin(angle)),orange,10)
        ball(dr,322,322,23,orange)
        clock=clock.resize((542,542),Image.Resampling.LANCZOS)
        im.paste(clock,(269,648),mask(542,542,271))
    elif i==12:
        im=heading('night',3,'THE DEADLINE')
        title(im,t,['Otto sets its','own alarm.'],y=176,size=94)
        note(im,t,['At 18:30, one text goes out.'],414)
        screen(im,live('missing',4.81+t),(903,182,1784,772),848,966,t)
    elif i==13:
        im=heading('paper',3,'THE DEADLINE')
        title(im,t,['Delivered at 18:29?'],dark,184)
        note(im,t,['The check is cancelled. No text goes out.'],317,dark,45)
        screen(im,live('early',4.83+t),(130,180,892,817),814,927,t)
    elif i==14:
        im=paper('end').copy()
        title(im,t,['Alex closed the tab.'],dark,234,95)
        u=ease((t-.34)/.31)
        if u>0:text(im,(64-54*(1-u),363),'Otto kept his promise.',93,'#BA490D','b',maxw=942)
        put(im,art(2,648),299,516+7*cos(2*t))
        dr=ImageDraw.Draw(im)
        dr.rectangle((0,1190,1080,1350),cream)
        text(im,(540,1235),'Scripted Otto   /   Live SMS   /   Simulated deliveries',36,dark,'m','m',947)
    return im
