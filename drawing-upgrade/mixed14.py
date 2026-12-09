"""Mixed PDF / CAD straight-line geometry, in the aligned display coordinates.
Advisory: no comparison of line styles, curves, fills, fonts or multiplicity.
Original raster comparison is never removed.
"""
import math
import numpy as np
import cv2
import engine as E
import vector_engine as V
import advanced as ADV

def segments(items,curves=False):
    return [np.asarray([p,q],float) for i in items if i['kind'] in (('l','c') if curves else ('l',)) for p,q in zip(i['pts'],i['pts'][1:]) if np.linalg.norm(q-p)>1e-8]

def uncovered(A,B,tol,shape,curves=False):
    """Subtract collinear overlapping intervals, regardless of split or reversed lines.
    A/B are geometric segments in one coordinate system, not pixels.
    """
    if len(A)+len(B)>25000:raise ValueError('Limit 25 000 odcinków w porównaniu mieszanym.')
    cell=max(32.,max(shape)/50.,tol*4);grid={};entries=0
    def cells(seg):
        lo=np.floor((seg.min(0)-tol)/cell).astype(int);hi=np.floor((seg.max(0)+tol)/cell).astype(int)
        if int(hi[0]-lo[0]+1)*int(hi[1]-lo[1]+1)>10000:raise ValueError('Odcinek poza zakresem wspólnego arkusza.')
        return ((x,y) for x in range(lo[0],hi[0]+1) for y in range(lo[1],hi[1]+1))
    for j,s in enumerate(B):
        for k in cells(s):
            grid.setdefault(k,[]).append(j);entries+=1
            if entries>500000:raise ValueError('Limit indeksu odcinków.')
    result=[];common=total=0.;checks=0
    for s in A:
        p,q=s;d=q-p;length=float(np.linalg.norm(d));total+=length
        u=d/length;n=np.array([-u[1],u[0]])
        ids=set()
        for k in cells(s):ids.update(grid.get(k,()))
        checks+=len(ids)
        if checks>3_000_000:raise ValueError('Limit kandydatów wektorowych.')
        intervals=[]
        for j in ids:
            z=B[j]-p
            if not curves:
                if np.max(np.abs(z@n))>tol:continue
            else:
                # Clip the candidate to the portion within the tolerance strip.
                # Require compatible tangent directions to avoid counting crossings.
                delta=z[1]-z[0];norm=np.linalg.norm(delta)
                if norm<1e-8 or abs(delta@n)>norm*.25:continue
                h0,h1=z@n;dh=h1-h0
                if abs(dh)<1e-12:
                    if abs(h0)>tol:continue
                else:
                    l,r=sorted(((-tol-h0)/dh,(tol-h0)/dh))
                    l=max(0.,l);r=min(1.,r)
                    if r<=l:continue
                    z=np.asarray([z[0]+delta*l,z[0]+delta*r])
            t=sorted(z@u);lo=max(0.,float(t[0]));hi=min(length,float(t[1]))
            if hi>lo:intervals.append((lo,hi))
        # Position tolerance must not silently erase a completely unmatched short segment.
        if not intervals:
            result.append(s.copy());continue
        last=0.
        for lo,hi in sorted(intervals):
            if lo>last:
                if lo-last>tol:result.append(np.array([p+u*last,p+u*lo]))
            if hi>last:common+=hi-max(last,lo);last=hi
        if length-last>tol:result.append(np.array([p+u*last,q]))
    return result,common,total

def compare_segments(A,B,base,tol,curves=False):
    ra,ca,ta=uncovered(A,B,tol,base.shape[:2],curves);rb,cb,tb=uncovered(B,A,tol,base.shape[:2],curves)
    image=base.copy();H,W=image.shape[:2];changes=[]
    for group,color,added in ((ra,(225,70,42),False),(rb,(25,90,220),True)):
        for s in group:
            pts=np.rint(s).astype(np.int32)
            cv2.line(image,tuple(pts[0]),tuple(pts[1]),color,2,cv2.LINE_AA)
            lo=np.maximum([0,0],np.floor(s.min(0)).astype(int)-4);hi=np.minimum([W,H],np.ceil(s.max(0)).astype(int)+5)
            if np.any(hi<=lo):continue
            changes.append(dict(x=int(lo[0]),y=int(lo[1]),w=int(hi[0]-lo[0]),h=int(hi[1]-lo[1]),added=int(added),removed=int(not added),type='Brak pokrycia odcinka – '+('B' if added else 'A'),old='',new=''))
    changes.sort(key=lambda c:(c['y']//40,c['x']))
    cover=2*(ca+cb)/max(1e-9,2*(ta+tb))
    method=f'Mieszane PDF/CAD – pokrycie długości {cover:.1%}; tylko odcinki; tolerancja {tol:.3g} px'
    return E.Result('Odcinki PDF/CAD – Cały arkusz',image,changes,-1.,method,len(rb),len(ra),unit='fragmenty odcinków'),cover

def mixed_compare(docs,pages,imgs,r,dpi,tol_mm,curves=False):
    if {d.kind for d in docs}!={'pdf','cad'}:raise ValueError('Wymagana para PDF i CAD.')
    idx=next(i for i,d in enumerate(docs) if d.kind=='pdf');cad=1-idx
    # PDF page size is a floating value; PDFium rounds bitmap dimensions up.
    # Preserve nominal physical isotropic scale instead of stretching vectors by the rounded dimensions.
    import pymupdf
    with pymupdf.open(docs[idx].path) as d:
        page=d[pages[idx]];nominal=min(dpi/72.,6000./max(page.rect.width,page.rect.height))
    pdf_items,paths,images,sx=V.extract(docs[idx].path,pages[idx],imgs[idx].shape,nominal=nominal,adaptive=curves)
    if not paths:raise ValueError('PDF nie ma ścieżek wektorowych.')
    # Obtain the actual Matplotlib WCS -> pixel affine, and prove identical rendering.
    rendered,M=docs[cad].render(pages[cad],dpi,return_transform=True)
    if rendered.shape!=imgs[cad].shape or not np.array_equal(rendered,imgs[cad]):
        raise ValueError('Nie potwierdzono zgodności współrzędnych renderowania CAD.')
    cad_items,mm,unsupported,nonplanar=ADV.cad_items(docs[cad],pages[cad])
    if nonplanar:raise ValueError('Geometria CAD nieplanarna – porównanie odcinków pominięto.')
    M=M.copy();M[:,:2]/=mm or 1.
    items=[None,None];items[idx]=pdf_items;items[cad]=V.transform(cad_items,M)
    A,B=[segments(V.transform(x,t),curves) for x,t in zip(items,(r.transform_a,r.transform_b))]
    if not A or not B:raise ValueError('Brak odcinków w jednej z rewizji.')
    tol=max(.01,tol_mm*72/25.4*sx*float(np.linalg.norm((r.transform_a,r.transform_b)[idx][:,0])))
    gray=np.min(r.image,axis=2);base=np.repeat(np.where(gray<250,210,255).astype(np.uint8)[:,:,None],3,axis=2)
    result,cover=compare_segments(A,B,base,tol,curves)
    note=f'Mieszane PDF/CAD: {len(A)}/{len(B)} odcinków, pokrycie {cover:.1%}. Tolerancja w mm na papierze PDF, po wyrównaniu rastrowym. Nie potwierdza skali detalu, ignoruje style, teksty, krzywe i krotność odcinków. Pełny raster zachowano.'
    if curves:
        result.name='Ścieżki PDF/CAD – Cały arkusz';result.method=result.method.replace('tylko odcinki','odcinki + aproksymowane krzywe');note=note.replace('teksty, krzywe i krotność','teksty i krotność')+' Krzywe są aproksymowane odcinkami; pokrycie nie jest dowodem identyczności promieni.'
    note+=' Nominalna skala PDF bez rozciągania od zaokrąglania rozmiaru bitmapy.'
    if images or unsupported:note+=' PDF ma obrazy lub CAD ma pominięte typy obiektów.'
    if cover<.5:note+=' NISKIE POKRYCIE – sprawdź położenie, skalę i format eksportu.'
    return result,note
