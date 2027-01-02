"""Original fixed-camera synthetic loading yard fixture, no real-world footage."""
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import numpy as np
from pathlib import Path
import random, math, os
out=Path(os.environ.get('CAMX2_YARD_RENDER','/tmp/camx2-yard'))
out.mkdir(parents=True,exist_ok=True)
W,H=1200,820
rng=np.random.default_rng(27)
texture=np.clip(np.array([65,69,70],float)+rng.normal(0,3,(H,W,1)),0,255).astype('uint8')
base=Image.fromarray(texture,'RGB')
d=ImageDraw.Draw(base)
def rect(box,color,outline=None,width=1):d.rectangle(box, fill=color,outline=outline,width=width)
# Warehouse roof, roofing ribs and shaded facade with loading bays
rect((0,0,W,142),(128,139,137))
for x in range(0,W,24):d.line((x,0,x,142),fill=(151,160,156),width=2)
rect((0,127,W,179),(40,48,50));rect((0,130,W,167),(103,111,110))
for x in range(82,1120,155):
 rect((x,140,x+110,173),(36,42,44))
 for y in range(146,171,5):d.line((x+6,y,x+102,y),fill=(74,83,84),width=1)
 for xp in [x-6,x+116]:rect((xp,172,xp+5,193),(207,170,73))
# curb and apron
rect((0,177,W,198),(164,161,147));rect((0,198,W,202),(105,107,101))
for x in range(73,1120,155):d.line((x,202,x,365),fill=(167,164,149),width=3)
# Road center and parking lanes
for x in range(38,W,86):d.line((x,465,x+40,465),fill=(176,174,154),width=3)
for x in range(50,W,112):d.line((x,590,x,740),fill=(198,195,180),width=3)
d.line((30,740,W-30,740),fill=(190,185,171),width=4)
d.line((0,560,W,560),fill=(147,151,142),width=2)
# asphalt seams, drain grilles
random.seed(17)
for _ in range(45):
 x=random.randint(25,W-30);y=random.randint(210,735);d.line((x,y,x+random.randint(5,35),y+random.randint(-3,3)),fill=(52,55,55),width=1)
for x in [100,1120]:
 rect((x,416,x+25,433),(46,49,49))
 for j in range(5):d.line((x+3,419+j*3,x+22,419+j*3),fill=(112,115,113))
# lower security verge and vegetation
rect((0,759,W,820),(83,93,73))
for x in range(0,W,30):
 d.line((x,749,x,773),fill=(33,39,37),width=3)
d.line((0,751,W,751),fill=(31,37,36),width=3)
for cx in range(25,W,42):
 for _ in range(16):
  x=cx+random.randint(-16,16);y=797+random.randint(-16,16);r=random.randint(8,17)
  d.ellipse((x-r,y-r,x+r,y+r),fill=random.choice([(63,79,55),(83,97,65),(53,70,50),(90,101,66)]))
def car(im,cx,cy,color,angle=0,van=False):
 l,w=(172,79) if van else (133,61)
 layer=Image.new('RGBA',(l+30,w+30));g=ImageDraw.Draw(layer)
 x,y=15,15
 g.rounded_rectangle((x+7,y+10,x+l+10,y+w+12),radius=12,fill=(10,13,13,90))
 for py in [y-2,y+w-4]:
  for px in [x+25,x+l-35]:
   g.rounded_rectangle((px,py,px+24,py+10),radius=3,fill=(25,29,30,255))
 g.rounded_rectangle((x,y,x+l,y+w),radius=11 if not van else 6,fill=(*color,255),outline=(41,46,47,255),width=2)
 lighter=tuple(min(255,c+22)for c in color)
 g.rounded_rectangle((x+5,y+4,x+l-5,y+w-4),radius=8,outline=(*lighter,255),width=2)
 # windshield and roof; cabin faces positive x
 glass=(53,75,81,255)
 g.rounded_rectangle((x+l-40,y+7,x+l-17,y+w-7),radius=5,fill=glass)
 g.line((x+l-20,y+11,x+l-20,y+w-11),fill=(101,123,127,255),width=2)
 if not van:
  g.rounded_rectangle((x+16,y+8,x+35,y+w-8),radius=5,fill=glass)
  g.rounded_rectangle((x+37,y+10,x+l-42,y+w-10),radius=5,fill=(*lighter,255),outline=(*color,255))
 else:
  g.rounded_rectangle((x+9,y+9,x+l-48,y+w-9),radius=3,fill=(*lighter,255),outline=(*color,255))
  for x1 in range(x+17,x+l-55,17):g.line((x1,y+13,x1,y+w-13),fill=(*color,255),width=1)
 for yp in [y+5,y+w-13]:
  g.rounded_rectangle((x+l-7,yp,x+l-1,yp+8),radius=2,fill=(225,224,190,255))
  g.rounded_rectangle((x+1,yp,x+7,yp+8),radius=2,fill=(143,45,36,255))
 layer=layer.rotate(angle,expand=True,resample=Image.Resampling.BICUBIC)
 im.paste(layer,(round(cx-layer.width/2),round(cy-layer.height/2)),layer)
# Perspective projection from near-overhead fixed oblique view, broad far perspective.
# Calculate inverse transform by matching four camera-view trapezoid points.
src=[(0,0),(W,0),(W,H),(0,H)]
dst=[(75,8),(1125,36),(1240,806),(-55,775)]
A=[];b=[]
for (x,y),(u,v) in zip(dst,src):
 A += [[x,y,1,0,0,0,-u*x,-u*y],[0,0,0,x,y,1,-v*x,-v*y]];b +=[u,v]
coeff=np.linalg.solve(A,b)
for f in range(5):
 im=base.copy()
 for cx,col in [(104,(115,128,137)),(215,(48,72,83)),(437,(175,176,165)),(992,(50,60,65)),(1105,(122,126,120))]:car(im,cx,663,col,angle=90)
 car(im,188,286,(166,180,177),angle=90,van=True)
 car(im,1000,283,(151,160,155),angle=90,van=True)
 car(im,198+f*190,384,(206,208,201),van=True)
 im=im.transform((1200,820),Image.Transform.PERSPECTIVE,tuple(coeff),Image.Resampling.BICUBIC).crop((78,40,1122,790)).resize((900,576),Image.Resampling.LANCZOS)
 im=im.filter(ImageFilter.GaussianBlur(.25))
 ar=np.asarray(im).astype(np.float32);ar+=rng.normal(0,.8,ar.shape[:2])[:,:,None];im=Image.fromarray(np.clip(ar,0,255).astype('uint8'))
 d2=ImageDraw.Draw(im)
 font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf',13)
 d2.rectangle((12,12,334,35),fill=(25,30,30))
 d2.text((19,15),'CAM 01  ·  SIMULATED LOADING YARD',font=font,fill=(234,235,223))
 im.save(out/f'yard-{f+1:02d}.png')
