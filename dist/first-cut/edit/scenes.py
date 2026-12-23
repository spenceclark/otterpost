from cut import *
# Cut points in seconds, all on exact 30 fps boundaries.
cuts=[0,3.3,8,11.5,16.1,18.5,20.1,22.8,25,28.4,31.6,34.3,37.6,41.3,44.3,47.3,50,54.1,57.8,60.3,62.3,65.4,69]
def scene(i,t):
 D=cuts[i+1]-cuts[i]; q=clamp(t/D)
 def panel(kind,n,label,title,detail,src,crop,width=922,center=(1365,540),sz=102,y=287,mx=735,anim=True,zoom=0):
  im=bg(kind).copy()
  lead(im,n,label,title,detail,t,kind=='deep',mx,sz,y)
  frame(im,src,crop,center,width,t if anim else 10,z=1+zoom*sm(q))
  return im
 if i==0:
  im=bg('start').copy()
  text(im,(94,365+22*(1-ease(t/.38))),'Meet Otto.',178,dark,'b',maxw=930)
  lines(im,111,610,["A delivery assistant with","a promise to keep."],62,dark,'m',844,1.19,t)
  marks(im,114,905,'#ED702C')
  put(im,art(2,826),1071+210*(1-ease(t/.52)),119+7*cos(t*2.2))
 elif i==1:
  im=panel('deep','01','LIVE SMS',["Where’s","my parcel?"],["Alex asks for a text","if the parcel runs late."] if t<3 else ["Alex closes the page.","Otto keeps watch."],live('opt',3.85+t*1.16),(179,164,905,803),915,(1369,534),120,294,740)
 elif i in [2,3,4]:
  im=bg('phone').copy()
  pos=[1.18+t,7.05+t*11.55/4.6,18.6+t][i-2]
  frame(im,live('phone',pos),(0,0,1920,1080),(960,578),1552,10,h=873,r=42)
 elif i==5:
  im=bg('deep').copy()
  chap(im,'01','LIVE SMS',cream,orange)
  text(im,(105,240),"Three parcels. One reply.",110,cream,maxw=1708)
  frame(im,live('link',4.6+t*.97),(185,149,1136,353),(960,630),1660,t,r=31)
  progress(im,1,True)
 elif i==6:
  im=panel('deep','01','LIVE SMS',["Back in","the chat."],["Alex links the text.","Otto replies on the web."],live('link',8.9+t),(906,173,1728,705),1002,(1340,533),114,296,686)
 elif i==7:
  im=bg('offline').copy()
  lines(im,99,335,["What if Otto","goes offline?"],147,dark,mx=1050,t=t)
  progress(im,2)
 elif i==8:
  im=panel('light','02','HANDOVER',["Dispatch","takes over."],["The 18:30 check","stays on the case."],live('off',13.25+t*4.55/D),(511,145,1214,641),951,(1353,530),115,299)
 elif i==9:
  im=bg('deep').copy()
  chap(im,'02','HANDOVER',cream,orange)
  text(im,(104,221),"A human replies.",105,cream)
  pos=22.17+4.43*t/2.05 if t<2.05 else 30.95+(t-2.05)*1.42
  frame(im,live('off',pos),(513,694,1211,936),(960,642),1440,10,r=34)
  progress(im,2,True)
 elif i==10:
  im=panel('light','02','HANDOVER',["Otto’s back."],["Dispatch is still","in charge."],shot('0211'),(515,146,1212,505),969,(1346,524),116,337,721,zoom=.018)
 elif i==11:
  im=bg('hook').copy()
  lines(im,103,304,["The webhook","we didn’t get."],130,cream,mx=1040,t=t)
  text(im,(112,667),"No deadline alert from Logistics.",51,pale,'m')
  angle=(.25+sm(t/2.3)*.25)*2*pi;dr=ImageDraw.Draw(im)
  dr.line((1480,535,1480+203*cos(angle),535+203*sin(angle)),orange,10)
  ball(dr,1480,535,23,orange)
  progress(im,3,True)
 elif i==12:
  im=panel('deep','03','THE DEADLINE',["Otto sets its","own alarm."],["At 18:30, one text","goes out."],live('missing',4.81+t),(903,182,1784,772),976,(1346,528),105,287,696)
 elif i==13:
  im=panel('light','03','THE DEADLINE',["Delivered","at 18:29?"],["The check is cancelled.","No text goes out."],live('early',4.83+t),(130,180,892,817),915,(1360,530),119,268,730)
 elif i==14:
  im=panel('deep','04','LOGISTICS 12',["The vendor","strikes back."],["Monday’s delivery fails.","Otto books Tuesday."],shot('04a07'),(130,182,887,598),913,(1362,523),110,285,750,zoom=.019)
 elif i==15:
  im=panel('deep','04','LOGISTICS 12',["Tuesday","fails too."],["The old booking blocks","Otto from trying again."],live('second',3.94+t),(130,182,887,598),913,(1362,523),114,285,750,anim=False)
 elif i==16:
  im=bg('deep').copy()
  lead(im,'04','LOGISTICS 12',["Dispatch","tries too."],["Same parcel.","Same problem."],t,True,715,114,290)
  v=sm((t-2.2)/.43)
  # Keep the owner and booking warning legible together through the handover.
  top=259
  height=598+173*v
  width=round(701*890/height)
  frame(im,live('take',4+t*4.35/D),(512,top,1213,top+height),(1355,536),width,t)
  if t>2.73:
   dr=ImageDraw.Draw(im)
   dr.rounded_rectangle((958,874,968,874+round(76*ease((t-2.73)/.2))),5,fill=orange)
 elif i==17:
  im=bg('bug').copy()
  lines(im,100,246,["Houston, we have","a problem."],130,cream,mx=1165,t=t)
  lines(im,109,640,["We reproduced five bugs without Otto","and reported them to the vendor."],52,amber,'m',1160,1.28,t)
 elif i==18:
  im=bg('later').copy()
  text(im,(110,286),"A little while later…",68,dark,'m')
  lines(im,104,414,["Logistics 12.1","arrives."],133,dark,mx=1000,t=t)
  postmark(im,1200+int(96*(1-ease(t/.22))),239-108*(1-ease(t/.23)),"LOGISTICS","12.1")
 elif i==19:
  im=panel('light','04','LOGISTICS 12.1',["Same failed","delivery."],["This time, Otto can","book again."],live('fix',22.1+t*1.10),(512,496,1214,1040),928,(1351,523),109,290,724)
 elif i==20:
  im=panel('light','04','LOGISTICS 12.1',["Wednesday","is booked."],["A second redelivery","for the same parcel."],shot('04b14'),(924,350,1760,752),956,(1345,528),105,292,714,zoom=.014)
 elif i==21:
  im=bg('end').copy()
  for j,line in enumerate(["Same Otto.","Same application.","Different vendor release."]):
   u=ease((t-j*.24)/.24)
   if u>0:text(im,(102-50*(1-u),296+j*149),line,112,dark if j<2 else '#C14C0B',maxw=1320)
  put(im,art(3,492),1370,197+11*cos(t*2.1))
  text(im,(110,893),"Fictional supplier. Real defects and fixes.",43,dark,'s')
  text(im,(111,963),"Scripted Otto  /  Live SMS in scene 1  /  Simulated delivery scenarios",31,'#446464','m')
 return im
if __name__=='__main__':
 if 'board' in sys.argv:
  board=Image.new('RGB',(4*440,6*249),'#222222')
  for i in range(len(cuts)-1):
   if i==3: t=3.45
   elif i==16:t=3.65
   else:t=(cuts[i+1]-cuts[i])*.77
   f=scene(i,t)
   f.resize((436,245),Image.Resampling.LANCZOS).save(work/f'pic{i}.jpg',quality=94)
   board.paste(f.resize((436,245),Image.Resampling.LANCZOS),((i%4)*440,(i//4)*249))
  board.save(work/'board.jpg',quality=95)
 else:
  for i in (map(int,sys.argv[1:]) if len(sys.argv)>1 else range(len(cuts)-1)):
   start=time.time()
   enc=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','1920x1080','-r','30','-i','-','-an','-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p','-c:v','libx264','-crf','13','-preset','veryfast','-threads','5','-g','30','-colorspace','bt709','-color_trc','bt709','-color_primaries','bt709',str(work/('%02d.mp4'%i))],stdin=subprocess.PIPE)
   for n in range(round(30*(cuts[i+1]-cuts[i]))):
    enc.stdin.write(scene(i,n/30).tobytes())
   enc.stdin.close();assert not enc.wait()
   print(i,round(time.time()-start,2),flush=True)
 reader.close()
