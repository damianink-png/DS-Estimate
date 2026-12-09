"""Reproducible, synthetic raster benchmark. No customer drawings.
Same input, tolerance, no rescaling. ZGmax uses actual pinned upstream functions.
This is not a GUI benchmark or a complete test of either product."""
import argparse,csv,json,sys,time
from pathlib import Path
import cv2,numpy as np
import engine as E
import views

p=argparse.ArgumentParser();p.add_argument('--upstream',required=True);p.add_argument('--out',required=True);args=p.parse_args()
sys.path.insert(0,str(Path(args.upstream).resolve()))
import diffcore as Z
cv2.setNumThreads(2);Z.WORKERS=2

def shape():
    a=np.full((420,620),255,np.uint8)
    cv2.rectangle(a,(70,70),(430,300),0,2)
    cv2.circle(a,(140,130),27,0,2);cv2.circle(a,(360,230),38,0,2)
    cv2.line(a,(85,280),(250,160),0,2);cv2.putText(a,'50 H7',(120,350),cv2.FONT_HERSHEY_SIMPLEX,1.1,0,2,cv2.LINE_AA)
    return a
def transform(im,dx,dy):
    return E.warp(im,E.shift(dx,dy),im.shape)
def measure(fn):
    times=[];result=None
    for _ in range(3):
        t=time.perf_counter();result=fn();times.append((time.perf_counter()-t)*1000)
    return result,round(float(np.median(times)),2)
def ds(a,b,auto=True):
    r=E.compare(a,b,auto=auto,allow_scale=False,tolerance=1,min_pixels=1)
    # Pixel masks in A coordinates, clipping only margins of original A for localization.
    rem=np.all(r.image==[225,70,42],axis=2)|np.all(r.image==[145,50,175],axis=2)
    add=np.all(r.image==[25,90,220],axis=2)|np.all(r.image==[145,50,175],axis=2)
    inv=cv2.invertAffineTransform(r.transform_a)
    def back(x):return cv2.warpAffine(x.astype(np.uint8),inv,(a.shape[1],a.shape[0]),flags=cv2.INTER_NEAREST)>0
    return (back(add),back(rem),r.added,r.removed)
def zg(a,b,auto=True):
    x=E.ink(a)*255;y=E.ink(b)*255
    if auto:
        m=Z.align_global(x,y,mode='euclidean')
        y=Z.apply_warp(y,m,x.shape)
    add,rem=None,None
    rem,add,_,_=Z.compare(x,y,1,(1,1),0,hatch=0,move=0)
    return add,rem,int(add.sum()),int(rem.sum())

base=shape();cases=[]
cases.append(('identyczne',base,base.copy(),None,True))
cases.append(('przesunięcie całego arkusza',base,transform(base,17,-12),None,True))
b=base.copy();cv2.circle(b,(265,115),20,0,2)
cases.append(('dodany otwór',base,b,(242,92,288,138),True))
cases.append(('otwór i przesunięcie arkusza',base,transform(b,17,-12),(242,92,288,138),True))
b=base.copy();cv2.rectangle(b,(110,320),(260,365),255,-1);cv2.putText(b,'55 H8',(120,350),cv2.FONT_HERSHEY_SIMPLEX,1.1,0,2,cv2.LINE_AA)
cases.append(('zmiana wymiaru',base,b,(110,320,260,365),False))
# Compare a pair of separately extracted views in the same orientation.
a=np.full((360,520),255,np.uint8);cv2.rectangle(a,(45,70),(220,190),0,2);cv2.circle(a,(85,120),22,0,2)
b=transform(a,115,75)
cases.append(('przesunięty pojedynczy rzut',a,b,None,True))
rows=[]
for name,a,b,roi,auto in cases:
    for label,fn in [('DS 0.9',ds),('ZGmax',zg)]:
        try:
            (add,rem,na,nr),ms=measure(lambda:fn(a,b,auto))
            outside=int((add|rem).sum());hit=None
            if roi:
                x,y,u,v=roi;inside=int((add|rem)[y:v,x:u].sum());outside-=inside;hit=inside>0
            rows.append(dict(case=name,engine=label,added=na,removed=nr,changed_outside_roi=outside,detected=hit,median_ms=ms,status='OK'))
        except Exception as e:
            rows.append(dict(case=name,engine=label,added=None,removed=None,changed_outside_roi=None,detected=None,median_ms=None,status=str(e)))
out=Path(args.out);out.mkdir(parents=True,exist_ok=True)
(out/'benchmark.json').write_text(json.dumps({'upstream':'4e9797d07176f1d38f860d88a7e3b79266aa8833','notes':'Synthetic raster only, 3 runs, two threads, 1 pixel tolerance, no scale, no hatch, no tile/move search in ZGmax. Different interpolation and geometry metrics can yield different pixel counts. Outside ROI counts use A coordinates. Not a complete product comparison.','rows':rows},ensure_ascii=False,indent=2),encoding='utf-8')
with (out/'benchmark.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
for r in rows:print(json.dumps(r,ensure_ascii=True))
if any(r['status']!='OK' for r in rows):raise RuntimeError('One or more benchmark cases failed; see report.')
