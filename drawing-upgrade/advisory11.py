"""Advisory analysis; never suppress the original result."""
import re
import cv2,numpy as np
import engine as E

def bom_rows(path,index):
    import pymupdf
    out={};ambiguous=set()
    with pymupdf.open(path) as d:
        for table in d[index].find_tables().tables:
            rows=table.extract()
            for i,row in enumerate(rows[:4]):
                keys=[re.sub(r'[^a-z0-9ąćęłńóśźż]','',str(v or '').casefold()) for v in row]
                pos=next((j for j,k in enumerate(keys) if k in ('poz','pozycja','item','pos','position','nrpoz')),None)
                qty=next((j for j,k in enumerate(keys) if k in ('qty','quantity','ilość','ilosc','szt','menge','anzahl')),None)
                if pos is None or qty is None:continue
                for r in rows[i+1:]:
                    if len(r)<=max(pos,qty):continue
                    key=str(r[pos] or '').strip()
                    if not re.fullmatch(r'\d+[a-zA-Z]?',key):continue
                    val=' | '.join(' '.join(str(v or '').split()) for v in r)
                    if key in out:ambiguous.add(key)
                    out[key]=val
                break
    return out,ambiguous

def bom_changes(docs,pages):
    (a,x),(b,y)=[bom_rows(d.path,i) for d,i in zip(docs,pages)]
    if not a or not b:return [],'BOM: brak jednoznacznej tabeli w obu PDF; nie oceniono zgodności.'
    return [{'field':'BOM poz. '+k,'old':a.get(k,''),'new':b.get(k,'')} for k in sorted(a.keys()|b.keys()) if k not in x|y and a.get(k)!=b.get(k)],f'BOM: odczytano {len(a)}/{len(b)} pozycji; niejednoznaczne: {len(x|y)}. Odczyt tabeli do weryfikacji.'

def hatch_region(m,period):
    # Adapted from ZGmax diffcore.hatch_region, maxwxyz, AGPL-3.0.
    # https://github.com/maxwxyz/ZGmax/blob/4e9797d07176f1d38f860d88a7e3b79266aa8833/programm/diffcore.py
    r=max(1,period//2)
    fat=cv2.dilate(m,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(2*r+1,2*r+1)))
    s=max(3,3*period)
    return cv2.morphologyEx(fat,cv2.MORPH_OPEN,np.ones((s,s),np.uint8))>0

def scan_filter(a,b,period):
    ia,ib=E.ink(a),E.ink(b)
    both=hatch_region(ia,period)&hatch_region(ib,period)
    w=(3*period)|1
    da=cv2.boxFilter(ia.astype(np.float32),-1,(w,w));db=cv2.boxFilter(ib.astype(np.float32),-1,(w,w))
    sup=both&(np.abs(da-db)<=.20*np.maximum(da,db))&(da>.05)&(db>.05)
    # Advisory only: this can suppress real differences in dense regions.
    B=b.copy();B[sup]=a[sup]
    return B,int(sup.sum())

def scan_results(imgs,rasters,pairs,ignores,tolerance,period):
    out=[]
    for i,r in enumerate(rasters):
        aa,bb=[im.copy() for im in imgs]
        if i:
            a,b=pairs[i-1]
            aa=aa[a[1]:a[3],a[0]:a[2]];bb=bb[b[1]:b[3],b[0]:b[2]]
        else:
            for j,im in enumerate((aa,bb)):
                for x,y,u,v in ignores[j]+[p[j] for p in pairs]:im[y:v,x:u]=255
        a=E.warp(aa,r.transform_a,r.image.shape[:2]);b=E.warp(bb,r.transform_b,r.image.shape[:2])
        b,n=scan_filter(a,b,period)
        z=E.compare(a,b,name='Filtr skanu – '+r.name,auto=False,tolerance=tolerance,min_pixels=1)
        z.method=f'Pomocniczy filtr gęstych obszarów: {n} px; sprawdź pełny wynik.'
        out.append(z)
    return out
