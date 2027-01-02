"""Elevation tiles of the front screen («جبهة إيران – إسرائيل»): the ground itself, not photos. Source: AWS Terrain Tiles (Terrarium encoding, public),
kept as small lossless webp in front/dem and served by our own server; the page colours and lights them. Heights are rounded (2 m, 5 m above 600 m);
land under sea level (the Caspian shore, the Jordan valley) is lifted just above zero so it is not painted as sea. Run only to change the area:
python3 scripts/build_front_dem.py"""
import json,math,io,os,sys,urllib.request,concurrent.futures as cf,numpy as np
from PIL import Image,ImageDraw
from scipy.ndimage import gaussian_filter
OUT=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),'front','dem')
def tx(lo,z):return int((lo+180)/360*2**z)
def ty(la,z):r=math.radians(la);return int((1-math.asinh(math.tan(r))/math.pi)/2*2**z)
R=[(3,-20,100,-20,65),(4,-10,100,-15,62),(5,5,88,-5,56),(6,20,75,8,48),(7,32.5,64,22.5,42),(8,33.6,36.8,29,34),(9,34,36.3,29.3,33.6)]
CASP=json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'caspian.json')))
REDO='redo' in sys.argv
J=[(z,x,y) for z,a,b,c,d in R for x in range(tx(a,z),tx(b,z)+1) for y in range(ty(d,z),ty(c,z)+1)]
def one(t):
    z,x,y=t;p=f'{OUT}/{z}/{x}/{y}.webp'
    if os.path.exists(p) and not REDO:return os.path.getsize(p)
    for k in range(4):
        try:b=urllib.request.urlopen(f'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png',timeout=30).read();break
        except Exception as e:
            if k==3:return -1
    a=np.asarray(Image.open(io.BytesIO(b)).convert('RGB')).astype(np.float64);e=a[...,0]*256+a[...,1]+a[...,2]/256-32768
    n=2**z;lon=(x+(np.arange(256)+.5)/256)/n*360-180;lat=np.degrees(np.arctan(np.sinh(np.pi*(1-2*(y+(np.arange(256)+.5)/256)/n))));LO,LA=np.meshgrid(lon,lat)
    if LO.max()>46 and LO.min()<55.5 and LA.max()>36 and LA.min()<47.6:                          # the Caspian lies under sea level: its shore is taken from a real line (scripts/caspian.json)
        im=Image.new('L',(256,256));ImageDraw.Draw(im).polygon([((lo+180)/360*n*256-x*256,(1-math.asinh(math.tan(math.radians(la)))/math.pi)/2*n*256-y*256) for lo,la in CASP],fill=255)
        w=gaussian_filter(np.asarray(im)/255.,.8);near=(LO>46)&(LO<55.5)&(LA>36)&(LA<47.6);e=np.where(near,np.where(w>.02,np.where(e<-60,e,-60)*w+2*(1-w),np.maximum(e,2)),e)
    jv=(LO>34.95)&(LO<36.0)&(LA>30.2)&(LA<33.3)&(e<1)                                          # the Jordan valley: land under sea level
    dead=jv&(LA<31.8)&(LA>31.0)&(LO>35.35)&(LO<35.62)&(e<-412);tib=jv&(LA>32.69)&(LA<32.92)&(LO>35.5)&(LO<35.66)&(e<-209)
    e[jv]=2;w=dead|tib
    if w.any():e=np.where(jv|w,2-42*gaussian_filter(w.astype(float),1.6),e)                     # the two lakes keep a soft shore
    st=np.where(e>600,5,2);q=np.round(e/st)*st;q[(e>0)&(q<1)]=1;q=np.clip(q,-4500,7000)+32768
    o=np.stack([q//256,q%256,np.zeros_like(q)],-1).astype(np.uint8);os.makedirs(os.path.dirname(p),exist_ok=True);Image.fromarray(o).save(p,'WEBP',lossless=True,method=4,quality=90);return os.path.getsize(p)
with cf.ThreadPoolExecutor(16) as ex:S=list(ex.map(one,J))
print(len(J),'tiles',sum(s for s in S if s>0)//1024,'KB failed',S.count(-1))

idx={}
for z,x,y in J:idx.setdefault(str(z),[]).append([x,y])
json.dump({z:[min(a for a,_ in L),max(a for a,_ in L),min(b for _,b in L),max(b for _,b in L)] for z,L in idx.items()},open(os.path.join(OUT,'index.json'),'w'))
