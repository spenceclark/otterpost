from source import *
from PIL import Image,ImageDraw,ImageFont,ImageFilter
from functools import lru_cache
import sys, math, time, csv
from math import sin, cos, pi

W,H=1920,1080
fps=30
work=base/'work'
cream='#FAF6EB'; dark='#003E42';teal='#00585A'; pale='#CEEEE2'; orange='#FF8C45';amber='#FFB46E'; rust='#9B3F09';white='#FFFCF4'; black='#062C31'
def clamp(x):
 return max(0,min(1,x))
def ease(x):
 return 1-(1-clamp(x))**4
def sm(x):
 v=clamp(x);return v*v*(3-2*v)
@lru_cache(None)
def font(size,style='b'):
 return ImageFont.truetype('C:/Windows/Fonts/'+dict(b='seguibl',m='seguisb',r='segoeui',s='segoeuib')[style]+'.ttf',size)
def text(im,xy,s,size,fill=dark,style='b',align='l',maxw=0,spacing=0):
 draw=ImageDraw.Draw(im)
 while maxw and font(size,style).getlength(s)+spacing*len(s)>maxw:size-=1
 f=font(size,style)
 x,y=map(round,xy)
 if spacing:
  for ch in s:
   draw.text((round(x),y+f.getbbox('H',anchor='ls')[1]*-1),ch,anchor='ls',font=f,fill=fill)
   x+=f.getlength(ch)+spacing
 else:draw.text((x,y),s,anchor=align+'t',font=f,fill=fill)
 return size
def lines(im,x,y,arr,sz,c,style='b',mx=780,leading=1.04,t=10):
 while max(font(sz,style).getlength(s) for s in arr)>mx:sz-=1
 for i,s in enumerate(arr):
  slide=ease((t-.045*i)/.33)
  text(im,(x-36*(1-slide),y+i*sz*leading),s,sz,c,style)
 return y+len(arr)*sz*leading
@lru_cache(None)
def art(idx,w):
 p=next((d.parent/'artwork').glob('*-'+str(idx)+'.png'))
 im=Image.open(p).convert('RGBA')
 im=im.crop(im.getbbox());return im.resize((w,round(im.height*w/im.width)),Image.Resampling.LANCZOS)
def put(im,p,x,y):
 im.paste(p,(round(x),round(y)),p)
def ball(dr,x,y,r,c):
 dr.ellipse((x-r,y-r,x+r,y+r),fill=c)
def new(c):return Image.new('RGB',(W,H),c)
def route(im,points,color,width=7,dash=21,gap=18):
 dr=ImageDraw.Draw(im)
 path=np.array(points,float);old=path[0];a=0
 for t in np.linspace(0,1,440):
  xy=np.array([(1-t)**3,3*(1-t)**2*t,3*(1-t)*t*t,t**3])@path
  a+=math.dist(old,xy)
  if a%(dash+gap)<dash:dr.line([tuple(old),tuple(xy)],color,width)
  old=xy
def marker(im,x,y,r,c,centre):
 dr=ImageDraw.Draw(im)
 ball(dr,x,y,r,c)
 dr.polygon([(x-r*.812,y+r*.58),(x+r*.812,y+r*.58),(x,y+1.81*r)],fill=c)
 ball(dr,x,y,r*.41,centre)
def marks(im,x,y,c,scale=1):
 dr=ImageDraw.Draw(im)
 for i in range(3):
  xx=x+i*41*scale
  dr.polygon([(xx,y+40*scale),(xx+20*scale,y),(xx+43*scale,y),(xx+23*scale,y+40*scale)],fill=c)
def chap(im,n,label,c,ac,x=107,y=100):
 dr=ImageDraw.Draw(im)
 dr.rounded_rectangle((x,y,x+76,y+49),radius=24,fill=ac)
 text(im,(x+38,y+11),n,31,dark,'b','m')
 text(im,(x+100,y+12),label,29,c,'s',spacing=4)
def progress(im,i,light=False):
 for j in range(4):
  a=104+j*62
  ImageDraw.Draw(im).rounded_rectangle((a,971,a+48,979),4,fill=(dark if i==2 and im.getpixel((20,20))==(255,140,69) else orange) if j+1==i else '#397174' if light else '#C5D5CD')
def lead(im,number,label,title,sub,t,darkbg=True,maxw=720,sz=108,top=282):
 col=cream if darkbg else dark
 chap(im,number,label,col,orange)
 y=lines(im,108,top,title,sz,col,mx=maxw,t=t,leading=1.06)
 if sub:
  lines(im,111,y+40,sub,46,pale if darkbg else '#315D5C','m',maxw,1.28,t)
 progress(im,int(number),darkbg)
def postmark(im,x,y,text1,text2):
 p=Image.new('RGBA',(550,550))
 dr=ImageDraw.Draw(p)
 for r,w in [(256,12),(235,3)]:
  dr.ellipse((275-r,275-r,275+r,275+r),outline=dark,width=w)
 text(p,(275,108),text1,36,dark,'s','m',spacing=0)
 dr.line((90,174,460,174),dark,4)
 text(p,(275,200),text2,137,dark,'b','m',340)
 dr.line((90,348,460,348),dark,4)
 marks(p,213,380,dark)
 put(im,p.rotate(10,resample=Image.Resampling.BICUBIC),x,y)
@lru_cache(None)
def bg(key):
 if key=='start':
  im=new(cream);dr=ImageDraw.Draw(im)
  ball(dr,1465,540,490,'#FFE3BF')
  route(im,[(830,1120),(1010,810),(1890,800),(1970,450)],'#EC8445',8,23,19)
  route(im,[(1190,-45),(1150,124),(1020,100),(966,263)],'#DC6F2F',8,22,20)
  marker(im,960,277,31,dark,cream)
  put(im,art(4,380),99,93)
 elif key=='phone':
  im=new(black)
  dr=ImageDraw.Draw(im)
  for r in range(490,1600,100):dr.ellipse((-330-r,1120-r,-330+r,1120+r),outline='#12454A',width=3)
  for r in range(320,1250,90):dr.ellipse((2100-r,60-r,2100+r,60+r),outline='#12454A',width=3)
  chap(im,'01','LIVE SMS',cream,orange,195,49);marks(im,1610,54,orange,.8)
 elif key in ('offline','hook','bug','later','end'):
  im=new(dict(offline=orange,hook=dark,bug=black,later=cream,end=cream)[key])
  dr=ImageDraw.Draw(im)
  if key=='offline':
   for i in range(4):
    r=270+i*95;dr.ellipse((1480-r,555-r,1480+r,555+r),outline='#FFB06A',width=5)
   ball(dr,1480,555,282,cream)
   put(im,art(3,440),1256,304)
   dr.line((1194,836,1752,265),cream,width=54)
   dr.line((1194,836,1752,265),dark,width=32)
   chap(im,'02','HANDOVER',dark,cream)
  elif key=='hook':
   chap(im,'03','THE DEADLINE',cream,orange)
   route(im,[(1160,1130),(880,663),(2120,618),(1870,-40)],'#2F7776',8)
   ball(dr,1480,535,320,cream)
   for j in range(60):
    a=j*pi/30;v=241 if j%5==0 else 264
    dr.line((1480+v*sin(a),535+v*cos(a),1480+280*sin(a),535+280*cos(a)),dark,11 if j%5==0 else 4)
   dr.line((1480,535,1436,701),dark,width=29)
   dr.line((1480,535,1480,770),dark,width=20)
  elif key=='bug':
   for i in range(3):
    dr.ellipse((1160+i*83,140+i*83,1960-i*83,940-i*83),outline='#16474A',width=4)
   marker(im,1555,485,195,orange,black)
   ball(dr,1555,485,105,orange)
   text(im,(1554,352),'!',251,black,'b','m')
   marks(im,110,115,orange,1.12)
  elif key=='later':
   route(im,[(826,1120),(946,603),(1613,1175),(1880,-80)],'#E28B4B',7)
   ball(dr,1475,532,306,cream)
  elif key=='end':
   put(im,art(4,383),99,70)
   ball(dr,1620,480,458,'#FFE0B6')
   route(im,[(1250,-60),(1190,440),(1800,1090),(2100,950)],'#DF813D',8)
 else:
  light=key=='light'
  im=new(cream if light else dark)
  dr=ImageDraw.Draw(im)
  for i in range(3):
   r=465+85*i
   dr.ellipse((1754-r,94-r,1754+r,94+r),outline='#F3DEBD' if light else '#0E5558',width=4)
  route(im,[(628,1130),(900,918),(729,660),(1286,617)],'#F0D4AB' if light else '#1B6163',6)
 return im
@lru_cache(None)
def mask(w,h,r):
 m=Image.new('L',(w*2,h*2))
 ImageDraw.Draw(m).rounded_rectangle((0,0,w*2-1,h*2-1),radius=r*2,fill=255)
 return m.resize((w,h),Image.Resampling.LANCZOS)
@lru_cache(None)
def shadow(w,h,r):
 sh=Image.new('RGBA',(w+128,h+128));ImageDraw.Draw(sh).rounded_rectangle((64,67,w+64,h+67),r,fill=(0,24,27,55));return sh.filter(ImageFilter.GaussianBlur(26))
def frame(im,src,box,center,w,t=10,h=None,r=36,z=1):
 l,u,rr,b=box
 if not h:h=round((b-u)*w/(rr-l))
 x=round(center[0]-w*.5+45*(1-ease(t/.35)));y=round(center[1]-h*.5)
 fac=src.width/1920
 inset=(rr-l)*(1-1/z)*.5; vert=(b-u)*(1-1/z)*.5
 src=src.resize((w,h),Image.Resampling.BICUBIC,box=tuple(v*fac for v in (l+inset,u+vert,rr-inset,b-vert)))
 put(im,shadow(w,h,r),x-64,y-54)
 im.paste(src,(x,y),mask(w,h,r))
@lru_cache(None)
def shot(key):
 return Image.open(next((d/'recording'/key[:-2]/'stills').glob(key[-2:]+'-*.png'))).convert('RGB')
class Source:
 def __init__(self):self.name=None;self.data=None
 def close(self):
  if self.name:
   self.proc.stdout.close();self.proc.wait();self.name=None
 def get(self,name,at):
  num=round(at*30)
  if self.name!=name or self.n>num or num-self.n>35:
   self.close()
   self.proc=subprocess.Popen(['ffmpeg','-loglevel','quiet','-ss',str(num/30),'-threads','2','-i',str(d/specs[name]),'-pix_fmt','rgb24','-threads','2','-f','rawvideo','-'],stdout=subprocess.PIPE)
   self.n=num-1;self.name=name
  while self.n<num:
   raw=self.proc.stdout.read(W*H*3)
   if len(raw)!=W*H*3:raise RuntimeError((name,num,self.n))
   self.data=Image.frombytes("RGB",(W,H),raw);self.n+=1
  return self.data
reader=Source()
def live(key,t):return reader.get(key,t)
