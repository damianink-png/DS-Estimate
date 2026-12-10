"""DS Drawing Compare 0.9: conservative supplementary filters and technical annotations.
SPDX-License-Identifier: AGPL-3.0-only
"""
import math,re
import cv2
import numpy as np
import engine as E
import vector_engine as V

def hatch_candidates(items,px_per_mm):
    """Identify likely periodic families of thin, diagonal straight strokes.
    Never classify a single diagonal, text, contour, or solid fill as hatch.
    Output is advisory; the original comparison is always retained.
    """
    groups={}; marked=set()
    for i,it in enumerate(items):
        if it['kind']!='l' or len(it['pts'])!=2 or not (0<it['w']<=.30*px_per_mm):continue
        p,q=it['pts'];d=q-p;length=float(np.linalg.norm(d))
        if length<2*px_per_mm:continue
        angle=math.atan2(d[1],d[0])%math.pi
        if min(abs(angle),abs(angle-math.pi/2),abs(angle-math.pi))<math.radians(12):continue
        k=int(math.floor(math.degrees(angle)/3+.500000001))
        groups.setdefault((k,it['style'],round(it['w']/max(.01,px_per_mm*.03))),[]).append((i,p,q))
    for (k,_,_),rows in groups.items():
        if len(rows)<6:continue
        th=math.radians(k*3);u=np.array([math.cos(th),math.sin(th)]);v=np.array([-u[1],u[0]])
        data=[]
        for i,p,q in rows:
            a,b=sorted((float(p@u),float(q@u)));n=float((p+q)@v/2)
            data.append((n,a,b,i))
        data.sort()
        # Find runs with comparable perpendicular spacing and overlapping projected spans.
        run=[];step=None
        def finish():
            if len(run)>=6 and step is not None:marked.update(r[3] for r in run)
        for row in data:
            if not run:run=[row];step=None;continue
            n,a,b,_=row;n0,a0,b0,_=run[-1];dist=n-n0
            shared=min(b,b0)-max(a,a0)
            good=.25*px_per_mm<=dist<=8*px_per_mm and shared>=.35*min(b-a,b0-a0)
            if good and (step is None or abs(dist-step)<=max(.15*px_per_mm,.18*step)):
                step=dist if step is None else .75*step+.25*dist
                run.append(row)
            else:finish();run=[row];step=None
        finish()
    return marked

def filter_items(items,px_per_mm,thin_mm=0.,hatch=False):
    flagged=hatch_candidates(items,px_per_mm) if hatch else set()
    thin={i for i,it in enumerate(items) if it['kind'] in ('l','c') and 0<it['w']<=thin_mm*px_per_mm} if thin_mm>0 else set()
    hidden=flagged|thin
    return [it for i,it in enumerate(items) if i not in hidden],len(flagged),len(thin),len(hidden)

def filtered_pdf(docs,pages,imgs,rasters,pairs,ignores,tol_mm,thin_mm,hatch):
    data=[V.extract(d.path,idx,im.shape) for d,idx,im in zip(docs,pages,imgs)]
    if not all(d[1] for d in data):return [],'Filtry wektorowe wymagają dwóch PDF zawierających ścieżki.'
    filtered=[];stats=[]
    for items,_,_,sx in data:
        kept,h,t,n=filter_items(items,72*sx/25.4,thin_mm,hatch);filtered.append(kept);stats.append((h,t,n))
    ia,ib=filtered;tol=max(.01,tol_mm/25.4*72*data[0][3])
    note=f'Wynik pomocniczy: pominięto A {stats[0][2]}, B {stats[1][2]} obiektów; możliwe kreskowanie {stats[0][0]}/{stats[1][0]}, cienkie linie {stats[0][1]}/{stats[1][1]}. Pełny wynik zachowano.'
    out=[]
    for k,r in enumerate(rasters):
        if k==0:A=V.select(ia,None,ignores[0]+[p[0] for p in pairs]);B=V.select(ib,None,ignores[1]+[p[1] for p in pairs])
        else:A=V.select(ia,pairs[k-1][0],());B=V.select(ib,pairs[k-1][1],())
        gray=np.min(r.image,axis=2);base=np.repeat(np.where(gray<250,215,255).astype(np.uint8)[:,:,None],3,axis=2)
        out.append(V.compare_items(V.transform(A,r.transform_a),V.transform(B,r.transform_b),base,tol,'Filtry PDF – '+r.name,note))
    return out,note

def normalize(s):
    return str(s).replace('%%c','Ø').replace('%%p','±').replace('%%d','°').replace('\u2212','-').replace('\u2300','Ø').replace('\u00d8','Ø').replace('\u00a0',' ').strip()

def category(a,b):
    a,b=normalize(a),normalize(b);t=a+' '+b
    if re.search(r'\b(?:S\d{3}(?:QL[12]?|J[02](?:\+N)?|JR|ML|MC)?|EN\s*AW[- ]?\d{4}|1\.\d{4}|C45|42CrMo4|16MnCr5)\b',t,re.I):return 'Tekst – możliwa zmiana materiału'
    if re.search(r'\bR(?:a|z|t|q)\s*=?\s*\d',t,re.I):return 'Tekst – możliwa chropowatość'
    if re.search(r'\b(?:WELD|SPOIN\w*|SCHWEISS\w*)\b|(?:^|[\s;])(?:a|z)\s*=?\s*\d+(?:[.,]\d+)?',t):return 'Tekst – możliwe oznaczenie spoiny'
    if re.search(r'[⏥⌖⟂∥⌒◎↗○⌭⌯⌓]|(?:^|\s)[|].+\d',t):return 'Tekst – możliwa tolerancja geometryczna'
    if re.search(r'[±]|\b(?:[HhGgFfKkMmNnPpRrSsTtUu]|JS|js)\d{1,2}\b|[+-]\d+[.,]\d+',t):return 'Tekst – możliwa tolerancja / pasowanie'
    if re.search(r'[Ø⌀]|\d',t):return 'Tekst – możliwy wymiar'
    return 'Zmiana tekstu'

def dimension_items(drawing,lay,scale):
    """Read native DIMENSION annotations before recursive decomposition.
    Actual measured value and explicit text are kept separate; no inferred units.
    """
    out=[]
    for ent in lay.query('DIMENSION'):
        try:
            d=ent.dxf;p=d.get('text_midpoint',d.defpoint);pos=np.array([p.x,p.y])*scale
            typ=int(d.dimtype)&15;measurement=float(ent.get_measurement())
            # Angular dimensions use degrees rather than drawing length units.
            value=measurement if typ in (2,5) else measurement*scale
            override=normalize(d.get('text','<>'))
            # Dimension geometry is still independently compared.
            label=f'Wymiar CAD {typ}: {value:.9g} | tekst: {override} | styl: {d.get("dimstyle","Standard")}'
            w=2.*scale
            out.append(dict(kind='t',pts=pos+np.array([[0,0],[w,0],[w,w],[0,w]]),w=w,text=label,style=('DIMENSION',typ)))
        except (ValueError,TypeError,AttributeError):continue
        except Exception:continue
    return out

def ecc_candidate(a,b,start,shape,allow_scale=False):
    """Rigid local refinement inspired by ZGmax diffcore.align_global.
    B->A, no shear, scale locked to the previous candidate. Caller independently scores.
    """
    # Warp by the existing candidate first, then estimate a small rigid residual.
    bw=E.warp(b,start,shape)
    fa=cv2.GaussianBlur(E.ink(a).astype(np.float32),(0,0),1.2)
    fb=cv2.GaussianBlur(E.ink(bw).astype(np.float32),(0,0),1.2)
    if min(fa.std(),fb.std())<.005:return None
    try:
        cc,inv=cv2.findTransformECC(fa,fb,np.eye(2,3,dtype=np.float32),cv2.MOTION_EUCLIDEAN,(cv2.TERM_CRITERIA_EPS|cv2.TERM_CRITERIA_COUNT,70,1e-5),None,5)
    except cv2.error:return None
    if not np.isfinite(cc) or cc<.5 or not np.isfinite(inv).all():return None
    # Reject large corrections (existing search handles large displacements).
    if abs(math.atan2(float(inv[1,0]),float(inv[0,0])))>math.radians(5) or np.linalg.norm(inv[:,2])>max(shape)*.06:return None
    residual=cv2.invertAffineTransform(inv);M=(np.vstack((residual,[0,0,1]))@np.vstack((start,[0,0,1])))[:2]
    if not allow_scale:
        z=np.linalg.norm(M[:,0]);M[:,:2]/=z
    return M

def cloud_rectangles(changes):
    # Non-destructive overlay: consolidate intersecting expanded bounding boxes.
    boxes=[]
    for c in changes:
        x,y,w,h=[int(c[k]) for k in ('x','y','w','h')]
        boxes.append([max(0,x-5),max(0,y-5),x+w+5,y+h+5])
    return boxes


def near_exact_translation(a, b):
    """Propose a translation on small images, then verify exact ink overlap at full size.

    Inspired by the coarse-to-fine registration in ZGmax (maxwxyz, AGPL-3.0),
    diffcore.align_global at 4e9797d. This uses a stricter translation-only check.
    """
    if a.shape!=b.shape or min(a.shape)<40:
        return None
    aa,bb=E.ink(a),E.ink(b)
    na,nb=cv2.countNonZero(aa),cv2.countNonZero(bb)
    if min(na,nb)<100 or min(na,nb)/max(na,nb)<.90:
        return None
    h,w=a.shape
    scale=min(1.,500/max(h,w))
    size=tuple(max(8,round(n*scale)) for n in (w,h))
    small=[cv2.resize(im.astype(np.float32),size,interpolation=cv2.INTER_AREA)
           for im in (bb,aa)]
    try:
        (dx,dy),response=cv2.phaseCorrelate(*small)
    except cv2.error:
        return None
    if not np.isfinite(dx+dy+response) or response<.4:
        return None
    x,y=round(dx*w/size[0]),round(dy*h/size[1])
    if abs(x)>w*.2 or abs(y)>h*.2:
        return None
    # Compare overlapping slices exactly and include clipped ink in the union.
    left,top,right,bottom=max(0,x),max(0,y),min(w,w+x),min(h,h+y)
    support=cv2.countNonZero(cv2.bitwise_and(aa[top:bottom,left:right],
                                           bb[top-y:bottom-y,left-x:right-x]))
    agreement=support/(na+nb-support)
    # In a pure addition/removal, the entire smaller drawing must match.
    # Otherwise use the stricter symmetric threshold.
    if agreement>=.985 or support==min(na,nb):
        return E.shift(x,y),float(agreement),'szybkie wyrównanie · zgodność konturów'
    return None
