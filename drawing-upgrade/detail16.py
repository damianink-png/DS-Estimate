"""Original-source detail rendering and conservative vector symbol hints."""
import base64,math,re,collections,xml.etree.ElementTree as ET
from pathlib import Path
import numpy as np
import cv2
import engine as E
import vector_engine as V
import advanced as ADV
from session10 import fingerprint
import pymupdf as fitz

SVG='http://www.w3.org/2000/svg'
XLINK='http://www.w3.org/1999/xlink'
ET.register_namespace('',SVG);ET.register_namespace('xlink',XLINK)
def data_svg(root):
    raw=ET.tostring(root,encoding='utf-8')
    if len(raw)>12_000_000:raise ValueError('Limit rozmiaru podglądu SVG.')
    return 'data:image/svg+xml;base64,'+base64.b64encode(raw).decode('ascii')

def safe_pdf_svg(page,box):
    """MuPDF SVG is rendered as image, never inserted into DOM as markup.
    Allow only inert SVG elements and local references; reject active/external content.
    """
    raw=page.get_svg_image(text_as_path=True)
    if len(raw)>12_000_000:raise ValueError('Limit rozmiaru źródłowego SVG.')
    root=ET.fromstring(raw)
    allowed={'svg','defs','g','path','use','clipPath','mask','rect','circle','ellipse','line','polyline','polygon','image','linearGradient','radialGradient','stop','pattern','symbol'}
    for node in root.iter():
        if node.tag.rsplit('}',1)[-1] not in allowed:raise ValueError('Nieobsługiwany element SVG.')
        for key,value in node.attrib.items():
            name=key.rsplit('}',1)[-1].lower();v=value.strip()
            if name.startswith('on') or name in ('style','base'):raise ValueError('Niedozwolony atrybut SVG.')
            if name=='href' and not (v.startswith('#') or (node.tag.endswith('image') and re.match(r'^data:image/(png|jpeg);base64,',v,re.I))):raise ValueError('Odwołanie zewnętrzne w SVG.')
            if 'url(' in v.lower() and not re.fullmatch(r'url\(\s*#[A-Za-z0-9_.:-]+\s*\)',v):raise ValueError('Odwołanie zewnętrzne w SVG.')
    x,y,u,v=box;root.set('viewBox',f'{x} {y} {u-x} {v-y}');root.set('width',str(u-x));root.set('height',str(v-y))
    return data_svg(root)

def source_box(layer,side,region):
    x,y,u,v=region;pts=np.array([[x,y],[u,y],[u,v],[x,v]],float)
    M=np.asarray(layer['matrices'][side],float)
    if M.shape!=(2,3) or not np.isfinite(M).all() or abs(np.linalg.det(M[:,:2]))<1e-10:raise ValueError('Nieprawidłowa transformacja źródła.')
    inv=cv2.invertAffineTransform(M);pts=pts@inv[:,:2].T+inv[:,2]
    if layer['crop']:pts+=np.asarray(layer['crop'][side][:2])
    return np.r_[pts.min(0),pts.max(0)]

def clip_box(box,w,h):
    x,y,u,v=map(float,box);r=(max(0.,x),max(0.,y),min(float(w),u),min(float(h),v))
    if r[2]-r[0]<.001 or r[3]-r[1]<.001:return None
    return r

def pdf_detail(path,index,dpi,pixel_box,mode):
    with fitz.open(str(path)) as doc:
        page=doc[index];w,h=page.rect.width,page.rect.height
        scale=min(dpi/72.,6000./max(w,h))
        box=clip_box(np.asarray(pixel_box)/scale,w,h)
        if box is None:return {'kind':'empty','note':'Obszar poza stroną źródłową.'}
        rect=fitz.Rect(box)
        if mode=='vector':
            try:return {'kind':'vector','src':safe_pdf_svg(page,box),'note':'PDF – oryginalne ścieżki i glify; obszar źródłowy, nie wyrównany raster.'}
            except (ValueError,RuntimeError,ET.ParseError):pass
        zoom=min(1200/72.,2048./max(rect.width,rect.height))
        if zoom<=0:raise ValueError('Nieprawidłowy fragment PDF.')
        pix=page.get_pixmap(matrix=fitz.Matrix(zoom,zoom),clip=rect,colorspace=fitz.csRGB,alpha=False)
        if max(pix.width,pix.height)>2052:raise ValueError('Limit renderowania fragmentu.')
        return {'kind':'tile','src':'data:image/png;base64,'+base64.b64encode(pix.tobytes('png')).decode('ascii'),'width':pix.width,'height':pix.height,'note':f'PDF – renderowany tylko fragment, {zoom*72:.0f} DPI. Źródłowe współrzędne, nie wyrównany raster.'}

def cad_detail(doc,index,dpi,pixel_box):
    im,M=doc.render(index,dpi,return_transform=True)
    box=clip_box(pixel_box,im.shape[1],im.shape[0])
    if box is None:return {'kind':'empty','note':'Obszar poza rysunkiem.'}
    items,mm,unsupported,nonplanar=ADV.cad_items(doc,index)
    if nonplanar:raise ValueError('Nieplanarna geometria CAD.')
    M=M.copy();M[:,:2]/=mm or 1.
    items=V.transform(items,M)
    x,y,u,v=box
    root=ET.Element('{'+SVG+'}svg',{'viewBox':f'{x} {y} {u-x} {v-y}','width':str(u-x),'height':str(v-y)})
    ET.SubElement(root,'{'+SVG+'}rect',{'x':str(x),'y':str(y),'width':str(u-x),'height':str(v-y),'fill':'white'})
    count=0;points=0
    for it in items:
        if it['kind'] not in ('l','c'):continue
        p=it['pts'];lo=p.min(0);hi=p.max(0)
        if hi[0]<x or hi[1]<y or lo[0]>u or lo[1]>v:continue
        count+=1;points+=len(p)
        if count>20000 or points>200000:raise ValueError('Limit ścieżek w podglądzie CAD.')
        ET.SubElement(root,'{'+SVG+'}polyline',{'points':' '.join(f'{a:.5f},{b:.5f}' for a,b in p),'stroke':'#202020','fill':'none','stroke-width':str(max(.3,min(3.,float(it['w']))))})
    return {'kind':'vector','src':data_svg(root),'note':'CAD – podgląd odcinków i aproksymowanych krzywych, bez tekstów, stylów i wypełnień. '+('Pominięte typy: '+str(unsupported) if unsupported else '')}

def details(data,index,region,mode):
    if mode not in ('vector','tile'):raise ValueError('Nieznany tryb detalu.')
    if not 0<=index<len(data['results']):raise ValueError('Nieprawidłowy wynik.')
    result=data['results'][index];layer=result.get('layer')
    if not layer:raise ValueError('Wybierz wynik mający powiązanie ze źródłowymi obrazami.')
    w,h=result['width'],result['height'];region=clip_box(region,w,h)
    if not region:raise ValueError('Pusty obszar.')
    meta=data['meta'];out=[]
    for i,spec in enumerate(meta['docs']):
        if fingerprint(spec['path'])!=meta['fingerprints'][i]:raise ValueError('Źródło zmieniło się od analizy.')
        doc=E.open_document(spec['path']);page=int(spec.get('page',0));box=source_box(layer,i,region)
        if doc.kind=='pdf':detail=pdf_detail(doc.path,page,meta['settings']['dpi'],box,mode)
        elif doc.kind=='cad':detail=cad_detail(doc,page,meta['settings']['dpi'],box)
        else:detail={'kind':'empty','note':'Obraz rastrowy nie ma wektorów źródłowych.'}
        if fingerprint(spec['path'])!=meta['fingerprints'][i]:raise ValueError('Źródło zmieniło się podczas renderowania.')
        out.append(detail)
    return {'a':out[0],'b':out[1],'region':region,'note':'Dwa źródłowe fragmenty odpowiadają obszarowi wyniku; mogą mieć inną orientację lub skalę. Nie są nowym wynikiem porównania.'}

GD=r'[⏥⌖⟂∥◎⌭⌯⌓⌒○↗]'
def pdf_symbols(path,index):
    """Only explicit glyphs in a rectangular frame, or closed triangular paths near a/z text.
    No inference of side, standard, welding process or datum interpretation.
    """
    out=[]
    with fitz.open(str(path)) as d:
        page=d[index];draw=page.get_drawings()
        if len(draw)>25000:return [],'limit ścieżek'
        words=page.get_text('words')
        frames=[];triangles=[]
        for item in draw:
            for v in item['items']:
                if v[0]=='re':
                    r=fitz.Rect(v[1])
                    if 5<=r.width<=200 and 3<=r.height<=35 and r.width>=r.height*.8:frames.append(r)
            lines=[v for v in item['items'] if v[0]=='l']
            if len(lines) not in (2,3):continue
            pts=[tuple(p) for v in lines for p in v[1:]]
            unique=list(dict.fromkeys((round(x,3),round(y,3)) for x,y in pts))
            if len(unique)!=3:continue
            p=np.asarray(unique);span=np.ptp(p,axis=0)
            if not (2<=span[0]<=28 and 2<=span[1]<=28):continue
            a,b=p[1]-p[0],p[2]-p[0]
            if abs(a[0]*b[1]-a[1]*b[0])<span[0]*span[1]*.2:continue
            if not any(abs(v[1].y-v[2].y)<.2 for v in lines):continue
            triangles.append(fitz.Rect(*p.min(0),*p.max(0)))
        if len(frames)*len(words)+len(triangles)*len(words)>2_000_000:return [],'limit kandydatów symboli'
        for r in frames:
            text=' '.join(str(w[4]) for w in words if r.contains(fitz.Rect(w[:4]).tl) and r.contains(fitz.Rect(w[:4]).br))
            if re.search(GD,text) and re.search(r'\d+[.,]\d+|\d+',text):out.append(('Ramka GD&T – glif i wartość',text))
        for r in triangles:
            near=fitz.Rect(r.x0-25,r.y0-10,r.x1+25,r.y1+10)
            texts=[str(w[4]) for w in words if near.contains(fitz.Rect(w[:4]).tl) and re.fullmatch(r'[az]\s*\d+(?:[.,]\d+)?',str(w[4]),re.I)]
            if len(texts)==1:out.append(('Możliwy trójkątny symbol spoiny',texts[0]))
    return out,''

def cad_symbols(doc,index):
    drawing=E.read_cad(doc.path);layout=drawing.layout(doc.pages[index]);out=[]
    for e in layout.query('TOLERANCE'):
        text=str(e.dxf.get('text','')).strip()
        if text:out.append(('Natywna ramka TOLERANCE CAD',text[:300]))
    for e in layout.query('INSERT'):
        name=str(e.dxf.name)
        if re.search(r'WELD|SPOIN|SCHWEISS',name,re.I):out.append(('Blok nazwany jak symbol spoiny',name[:200]))
    return out,''

def symbol_changes(docs,pages):
    data=[]
    for doc,i in zip(docs,pages):
        if doc.kind=='pdf':z,n=pdf_symbols(doc.path,i)
        elif doc.kind=='cad':z,n=cad_symbols(doc,i)
        else:return [],'Symbole: brak wektorów źródłowych.'
        if n:return [],'Symbole: '+n+'; nie oceniono.'
        data.append(collections.Counter(z))
    a,b=data;rows=[]
    for label in sorted({k[0] for k in a.keys()|b.keys()}):
        old=sorted((t,n) for (k,t),n in a.items() if k==label)
        new=sorted((t,n) for (k,t),n in b.items() if k==label)
        if old!=new:
            fmt=lambda v:'; '.join(f'{t} ×{n}' for t,n in v)[:1500]
            rows.append({'field':label,'old':fmt(old),'new':fmt(new)})
    return rows,'Symbole: pomocnicze kandydaty z jawnych glifów/ramek, trójkątnych ścieżek przy a/z lub natywnych obiektów CAD; wymagają oceny, brak kandydata nie potwierdza zgodności.'


def render_gray_region(page,z,box,shape):
    x,y,u,v=map(int,box);W,H=shape
    # PDFium retains the full-page integer device transform when rendering crops.
    # Subtract a tiny fraction only to avoid ceil() rounding exact integers upward.
    crop=tuple((s-1e-5)/z if s else 0. for s in (x,H-v,W-u,y))
    bmp=page.render(scale=z,crop=crop,grayscale=True)
    try:arr=np.array(bmp.to_pil().convert('L'))
    finally:bmp.close()
    if arr.shape!=(v-y,u-x):raise ValueError('Niezgodne granice kafelka PDFium.')
    return arr

def tiled_pages(a,b,dpi=400,tolerance=1,tile=1024):
    """Fixed page-coordinate comparison, no registration, no full bitmap.
    Render halo around each tile for the distance threshold. Count only core pixels.
    """
    if not 200<=dpi<=600 or not 0<=tolerance<=12 or not 64<=tile<=2048:raise ValueError('Parametry analizy HD poza zakresem.')
    if a.get_rotation()!=b.get_rotation() or not np.allclose(a.get_size(),b.get_size(),atol=.001,rtol=0):
        raise ValueError('Analiza HD wymaga jednakowych wymiarów i obrotu stron.')
    z=dpi/72.;W,H=[math.ceil(v*z) for v in a.get_size()]
    if (W,H)!=tuple(math.ceil(v*z) for v in b.get_size()):raise ValueError('Różne rozmiary bitmap w rozdzielczości HD.')
    if W*H>150_000_000:raise ValueError('Limit 150 mln pikseli analizy HD; zmniejsz DPI.')
    halo=tolerance+8;added=removed=0;rows=[];checked=0
    for y in range(0,H,tile):
        for x in range(0,W,tile):
            u,v=min(W,x+tile),min(H,y+tile);x0,y0=max(0,x-halo),max(0,y-halo);x1,y1=min(W,u+halo),min(H,v+halo)
            A=render_gray_region(a,z,(x0,y0,x1,y1),(W,H));B=render_gray_region(b,z,(x0,y0,x1,y1),(W,H))
            checked+=1
            if np.array_equal(A,B):continue
            ia,ib=E.ink(A),E.ink(B);ys=slice(y-y0,v-y0);xs=slice(x-x0,u-x0)
            if tolerance==0:
                ad=(ib[ys,xs]>0)&(ia[ys,xs]==0);rm=(ia[ys,xs]>0)&(ib[ys,xs]==0)
            else:
                da=cv2.distanceTransform(1-ia,cv2.DIST_L2,5);ad=(ib[ys,xs]>0)&(da[ys,xs]>tolerance);del da
                db=cv2.distanceTransform(1-ib,cv2.DIST_L2,5);rm=(ia[ys,xs]>0)&(db[ys,xs]>tolerance)
            na,nr=int(ad.sum()),int(rm.sum());added+=na;removed+=nr
            if na or nr:rows.append({'x':x,'y':y,'width':u-x,'height':v-y,'added':na,'removed':nr})
    return dict(width=W,height=H,dpi=dpi,tolerance=tolerance,tiles=checked,changedTiles=len(rows),added=added,removed=removed,rows=rows,
        note='Niezależna analiza PDF w układzie stron, bez wyrównania, masek, filtrów wielkości i wektora. Nie sumować z wynikiem głównym. Kafelki nie potwierdzają zgodności konstrukcyjnej.')

def hd_compare(data,dpi=400,tolerance=1):
    meta=data['meta'];specs=meta['docs'];paths=[Path(x['path']) for x in specs]
    if any(p.suffix.casefold()!='.pdf' for p in paths):raise ValueError('Analiza HD dostępna dla dwóch PDF.')
    if meta['pairs'] or any(meta['ignores']):raise ValueError('Analiza HD całego arkusza wymaga braku par i masek.')
    if [fingerprint(p) for p in paths]!=meta['fingerprints']:raise ValueError('Pliki źródłowe zmieniły się.')
    import pypdfium2 as pdfium
    with pdfium.PdfDocument(str(paths[0])) as a,pdfium.PdfDocument(str(paths[1])) as b:
        pa=a[int(specs[0].get('page',0))];pb=b[int(specs[1].get('page',0))]
        try:result=tiled_pages(pa,pb,int(dpi),int(tolerance))
        finally:pa.close();pb.close()
    if [fingerprint(p) for p in paths]!=meta['fingerprints']:raise ValueError('Pliki źródłowe zmieniły się podczas analizy.')
    return result
