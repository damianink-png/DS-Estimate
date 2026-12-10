"""Experimental 0.8 drawing analysis extensions. SPDX-License-Identifier: AGPL-3.0-only."""
import csv, hashlib, html, io, json, math, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path
import cv2
import numpy as np
from PIL import Image
import engine as E
import vector_engine as V

def manual_transform(a,b,allow_scale=False):
    a,b=np.asarray(a,float),np.asarray(b,float)
    if a.shape not in ((2, 2), (3, 2)) or b.shape != a.shape or not np.isfinite(a).all() or not np.isfinite(b).all():
        raise ValueError('Wskaż po dwa lub trzy odpowiadające punkty na obu rysunkach.')
    A=a-a.mean(0); B=b-b.mean(0)
    if len(a) == 2:
        da, db = a[1] - a[0], b[1] - b[0]
        length_a, length_b = np.linalg.norm(da), np.linalg.norm(db)
        if min(length_a, length_b) < 6:
            raise ValueError('Wskaż punkty oddalone od siebie o co najmniej 6 px.')
        ua, ub = da / length_a, db / length_b
        cosine = ua @ ub
        sine = ub[0] * ua[1] - ub[1] * ua[0]
        R = np.array([[cosine, sine], [-sine, cosine]])
        scale = length_a / length_b if allow_scale else 1.
    else:
        if min(np.linalg.svd(A,compute_uv=False)[-1],np.linalg.svd(B,compute_uv=False)[-1])<3:
            raise ValueError('Punkty muszą tworzyć trójkąt, nie leżeć na jednej linii.')
        U,S,VT=np.linalg.svd(B.T@A)
        R=U@VT
        if np.linalg.det(R)<0: raise ValueError('Punkty wskazują odbicie lustrzane. Sprawdź kolejność.')
        scale=S.sum()/(B*B).sum() if allow_scale else 1.
    if not .25<=scale<=4: raise ValueError('Niedopuszczalna zmiana skali.')
    L=R.T*scale; t=a.mean(0)-L@b.mean(0)
    err=np.max(np.linalg.norm(b@L.T+t-a,axis=1))
    if err>max(3.,.003*np.max(np.linalg.norm(A,axis=1))):
        raise ValueError('Punkty nie pasują do przesunięcia/obrotu w wybranej skali.')
    return np.column_stack((L,t))

def category(a,b):
    t=(a+' '+b).upper()
    if re.search(r'\b(?:S\d{3}(?:QL|J[02]|JR|ML)?|EN AW[- ]?\d{4}|1\.\d{4})\b',t):return 'Tekst – możliwa zmiana materiału'
    if re.search(r'\bR[AZ]\s*=?\s*\d',t):return 'Tekst – możliwa chropowatość'
    if re.search(r'(?:^|\s)[AZ]\s*=?\s*\d|WELD|SPOIN|SCHWEISS',t):return 'Tekst – możliwe oznaczenie spoiny'
    if re.search(r'[⏥⌖⟂∥⌒◎↗]|[±]|\b[HhGgFfKkMm]\d{1,2}\b',a+' '+b):return 'Tekst – możliwa tolerancja'
    if re.search(r'[Ø⌀]|\d',t):return 'Tekst – możliwy wymiar / tolerancja'
    return 'Zmiana tekstu'

def cad_items(doc,page,drawing=None):
    """Native WCS model/layout entities; use millimetres when $INSUNITS known."""
    from ezdxf import disassemble, units
    from ezdxf.path import make_path
    drawing=drawing or E.read_cad(doc.path); lay=drawing.layout(doc.pages[page])
    unit=int(drawing.units); mm=units.conversion_factor(unit,4) if unit in range(1,21) else None
    scale=mm or 1.
    items=[]; unsupported={}; nonplanar=0
    def add(kind,pts,width=0,text='',style=None):
        nonlocal nonplanar
        p=np.asarray([tuple(q) for q in pts],float)
        if p.ndim!=2 or len(p)<2 or not np.isfinite(p).all():return
        if p.shape[1]>=3 and np.ptp(p[:,2])>1e-6:nonplanar+=1
        items.append(dict(kind=kind,pts=p[:,:2]*scale,w=width,text=text,style=style,cad=cad))
    def skip(k):unsupported[k]=unsupported.get(k,0)+1
    for ent in disassemble.recursive_decompose(lay):
        k=ent.dxftype()
        try:
            d=ent.dxf
            style=(str(d.get('layer','0')),int(d.get('color',256)),str(d.get('linetype','BYLAYER')),int(d.get('lineweight',-1)))
            cad=dict(type=k,layer=style[0])
            if k=='CIRCLE' and ent.ocs().uz.isclose((0,0,1)):
                cad.update(diameter=float(d.radius)*2*scale,
                           center=[float(v)*scale for v in tuple(d.center)[:2]])
            if k=='LINE':add('l',[d.start,d.end],style=style)
            elif k in ('ARC','CIRCLE','ELLIPSE','LWPOLYLINE','POLYLINE','SPLINE'):
                path=make_path(ent)
                # Same physical approximation tolerance; preserve source contour points.
                pts=list(path.flattening(distance=max(1e-7,.01/scale),segments=12))
                if not pts:skip(k);continue
                if k in ('LWPOLYLINE','POLYLINE'):
                    for p,q in zip(pts,pts[1:]):add('l',[p,q],style=style)
                else:add('c',pts,style=style)
            elif k in ('TEXT','MTEXT','ATTRIB','ATTDEF'):
                txt=ent.plain_text() if hasattr(ent,'plain_text') else d.text
                h=float(d.get('char_height',1.) if k=='MTEXT' else d.get('height',1.))*scale
                if not txt.strip():continue
                from ezdxf.math import Vec3
                p=Vec3(d.insert);angle=math.radians(float(d.get('rotation',0.)));u=Vec3(math.cos(angle),math.sin(angle),0);v=Vec3(-math.sin(angle),math.cos(angle),0)
                width=max(.5,len(txt)*.55)*h/scale
                add('t',[p,p+u*width,p+u*width+v*h/scale,p+v*h/scale],h,txt,style)
            else:skip(k)
        except Exception:skip(k)
    return items,mm,unsupported,nonplanar

def cad_references(drawing, source):
    from pathlib import PureWindowsPath
    refs=[]
    for layout in drawing.blocks:
        block=layout.block
        if not int(block.dxf.get('flags',0)) & 12:
            continue
        path=str(block.dxf.get('xref_path','')).strip()
        win=PureWindowsPath(path)
        # Shared locations may not be reachable and should not block analysis.
        if not path or win.drive or path.startswith(('/', '\\')):
            status='Ścieżka zewnętrzna – do sprawdzenia'
        else:
            local=Path(source).parent/Path(path.replace('\\','/'))
            status='Plik dostępny lokalnie – zawartość poza analizą' if local.is_file() else 'Brak pliku względem rysunku'
        refs.append((block.dxf.name,path,status))
    return refs


def cad_compare(docs,pages,tol_mm):
    drawings=[E.read_cad(d.path) for d in docs]
    (a,ua,sa,za),(b,ub,sb,zb)=[cad_items(d,i,drawing) for d,i,drawing in zip(docs,pages,drawings)]
    refs=[f"{label} · {name} ({path or 'brak ścieżki'}): {status}"
          for label,d,drawing in zip(('A','B'),docs,drawings)
          for name,path,status in cad_references(drawing,d.path)]
    ref_note=' • Xref: '+'; '.join(refs) if refs else ''
    if not a and not b:raise ValueError('Nie rozpoznano obsługiwanej geometrii CAD.'+ref_note)
    if (ua is None)!=(ub is None):raise ValueError('Jednostki jednego CAD są nieznane. Porównanie wektorowe wstrzymano.')
    # Same coordinate system and scale for both, no independent fit.
    pts=np.vstack([i['pts'] for i in a+b]);lo=pts.min(0);hi=pts.max(0);z=min(16.,2000./max(1.,float(max(hi-lo))))
    M=np.array([[z,0,20-z*lo[0]],[0,-z,20+z*hi[1]]]);A=V.transform(a,M);B=V.transform(b,M)
    shape=(max(40,int(math.ceil((hi[1]-lo[1])*z))+41),max(40,int(math.ceil((hi[0]-lo[0])*z))+41))
    base=np.full((*shape,3),255,np.uint8)
    for i in A+B:
        cv2.polylines(base,[np.round(i['pts']).astype(np.int32)],i['kind']=='t',(185,185,185),1)
    # Match at geometric precision even on a large drawing; raster is merely a display.
    note='WCS, wspólna skala; '+('mm' if ua is not None else 'jednostki nieznane – tolerancja w jednostkach CAD')
    if sa or sb or za or zb:note+='; NIEPEŁNE: A '+str(sa)+', B '+str(sb)+f'; nieplanarne {za}/{zb}'
    note+=ref_note
    r=V.compare_items(A,B,base,max(1e-8,tol_mm*z),'Wektor – CAD',note,cad_tol=tol_mm,cad_unit='mm' if ua is not None else 'j. CAD')
    return r,note

def tesseract():
    root=Path(sys.executable).parent if getattr(sys,'frozen',False) else Path(__file__).parent
    for p in (root/'ocr'/'tesseract.exe',root/'tools'/'tesseract.exe'):
        if p.is_file():return str(p)
    exe=shutil.which('tesseract')
    if not exe:raise RuntimeError('Brak lokalnego silnika Tesseract OCR. Nie wykonano OCR.')
    return exe

def ocr_items(im,lang='pol+eng+deu+fra'):
    if not re.fullmatch(r'(?:pol|eng|deu|fra)(?:\+(?:pol|eng|deu|fra))*',lang):raise ValueError('Nieprawidłowy język OCR.')
    exe=tesseract();data_dir=Path(exe).parent/'tessdata'
    args=[exe,'stdin','stdout','-l',lang,'--psm','11','tsv']
    if data_dir.is_dir():args[3:3]=['--tessdata-dir',str(data_dir)]
    buf=io.BytesIO();Image.fromarray(im).save(buf,format='PNG')
    p=subprocess.run(args,input=buf.getvalue(),capture_output=True,timeout=120,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    if p.returncode:raise RuntimeError('OCR: '+p.stderr.decode('utf-8','replace')[-350:])
    groups={};low=0
    for row in csv.DictReader(io.StringIO(p.stdout.decode('utf-8','replace')),delimiter='\t'):
        txt=(row.get('text') or '').strip()
        if not txt:continue
        confidence=float(row['conf'])
        if confidence<60:low+=1
        key=tuple(row[k] for k in ('page_num','block_num','par_num','line_num'))
        x,y,w,h=[int(row[k]) for k in ('left','top','width','height')]
        groups.setdefault(key,[]).append((x,y,x+w,y+h,txt,confidence))
    items=[]
    for words in groups.values():
        x=min(w[0] for w in words);y=min(w[1] for w in words);u=max(w[2] for w in words);v=max(w[3] for w in words)
        txt=' '.join(w[4] for w in words)
        items.append(dict(kind='t',pts=np.array([[x,y],[u,y],[u,v],[x,v]],float),w=float(v-y),text=txt,style=None))
    return items,low

def ocr_compare(imgs,res,pairs,ignores,lang):
    (ia,la),(ib,lb)=[ocr_items(im,lang) for im in imgs]
    out=[]
    note=f'OCR {lang}: {len(ia)}/{len(ib)} wierszy, {la}/{lb} słów o niskiej pewności. Wszystkie odczyty do weryfikacji.'
    for k,r in enumerate(res):
        if k==0:A=V.select(ia,None,ignores[0]+[p[0] for p in pairs]);B=V.select(ib,None,ignores[1]+[p[1] for p in pairs])
        else:A=V.select(ia,pairs[k-1][0],());B=V.select(ib,pairs[k-1][1],())
        gray=np.min(r.image,axis=2);base=np.repeat(np.where(gray<250,185,255).astype(np.uint8)[:,:,None],3,axis=2)
        out.append(V.compare_items(V.transform(A,r.transform_a),V.transform(B,r.transform_b),base,3.,'OCR – '+r.name,note))
    return out,note

EXT={'.pdf','.dxf','.dwg','.png','.jpg','.jpeg','.tif','.tiff','.bmp','.webp'}
def drawing_key(path):
    if path.suffix.lower()=='.pdf':
        try:
            import pymupdf
            with pymupdf.open(path) as d:
                if len(d):
                    t=d[0].get_text()
                    m=re.search(r'(?:NR\s+RYSUNKU|DRAWING\s+(?:NO\.?|NUMBER)|ZEICHNUNGSNR\.?)\s*[:#]?\s*([A-Z0-9][A-Z0-9./_-]{3,})',t,re.I)
                    if m:return 'nr:'+m.group(1).casefold()
        except Exception:pass
    s=re.sub(r'(?i)[ _.-]+(?:rev(?:ision)?|rew(?:izja)?)[ _.-]*[a-z0-9]+$','',path.stem)
    return 'plik:'+s.casefold()

def group_folder(path):
    if not path.is_dir():raise ValueError('Nieprawidłowy folder.')
    files=[p for p in path.rglob('*') if p.is_file() and p.suffix.lower() in EXT]
    if len(files)>200:raise ValueError('Limit pilotażowy: 200 rysunków w każdym folderze.')
    out={}
    for p in sorted(files):out.setdefault(drawing_key(p),[]).append(p)
    return out

def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def safe_cell(s):
    s=str(s)
    return "'"+s if s.startswith(('=','+','-','@','\t','\r')) else s

def batch(req,cache):
    import bridge
    import views
    A,B=[Path(p).resolve() for p in req['folders']];dest=Path(req['folder']).resolve()
    if A==B or not dest.is_dir() or dest==A or dest==B or A in dest.parents or B in dest.parents:
        raise ValueError('Wybierz dwa różne foldery źródłowe i osobny folder raportu.')
    ga,gb=group_folder(A),group_folder(B)
    rows=[]
    settings=req.get('settings',{})
    for k in sorted(ga.keys()|gb.keys()):
        aa,bb=ga.get(k,[]),gb.get(k,[]);note='';counts=[]
        names=lambda ps,base:' | '.join(str(p.relative_to(base)) for p in ps)
        if len(aa)>1 or len(bb)>1:status='Do sprawdzenia – niejednoznaczna para'
        elif not aa:status='Nowy'
        elif not bb:status='Usunięty'
        elif digest(aa[0])==digest(bb[0]):status='Identyczny plik'
        else:
            status='Do sprawdzenia'
            try:
                da,db=[E.open_document(p) for p in (aa[0],bb[0])]
                if len(da.pages)!=len(db.pages):status='Różna liczba stron / układów'
                elif len(da.pages)>20:note='Limit pilotażowy: 20 stron na dokument.'
                elif da.kind=='cad' and db.kind=='cad' and da.pages!=db.pages:status='Różne układy CAD'
                else:
                    for idx in range(len(da.pages)):
                        ims=[d.render(idx,int(settings.get('dpi',160))) for d in (da,db)]
                        proposals,na,nb=views.propose(*ims,allow_scale=False)
                        pairs=[[list(p[0]),list(p[1])] for p in proposals if p[2]>=.90]
                        with tempfile.TemporaryDirectory(dir=cache) as td:
                            res=bridge.process({'op':'compare','docs':[{'path':str(p),'page':idx} for p in (aa[0],bb[0])],'settings':{**settings,'scale':False},'pairs':pairs},td)
                            counts.append(any(r['added'] or r['removed'] for r in res['results']))
                            if res['note']:note=(note+' '+res['note'])[-800:]
                    status='Wykryto różnice' if any(counts) else 'Nie wykryto różnic – sprawdź'
            except Exception as e:note=str(e)[:800];status='Błąd – do sprawdzenia'
        rows.append([k,names(aa,A),names(bb,B),status,len(counts),note])
    out=dest/'DS_raport_zbiorczy';i=1
    while out.exists():out=dest/f'DS_raport_zbiorczy_{i}';i+=1
    out.mkdir()
    headers=['Klucz','Stara rewizja','Nowa rewizja','Status','Porównane strony','Uwagi']
    with (out/'zestawienie.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f,delimiter=';');w.writerow(headers);w.writerows([[safe_cell(x) for x in r] for r in rows])
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    wb=Workbook();ws=wb.active;ws.title='Rewizje';ws.append(headers)
    for row in rows:ws.append([safe_cell(x) for x in row])
    for c in ws[1]:c.font=Font(bold=True,color='FFFFFF');c.fill=PatternFill('solid',fgColor='25364D')
    for col,w in zip('ABCDEF',(28,45,45,36,19,80)):ws.column_dimensions[col].width=w
    ws.freeze_panes='A2';ws.auto_filter.ref=ws.dimensions;wb.save(out/'zestawienie.xlsx')
    esc=lambda s:html.escape(str(s))
    table='<table><thead><tr>'+''.join('<th>'+esc(x)+'</th>' for x in headers)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+esc(x)+'</td>' for x in r)+'</tr>' for r in rows)+'</tbody></table>'
    (out/'raport.html').write_text('<!doctype html><meta charset="utf-8"><style>body{font:14px Arial;margin:24px}td,th{padding:7px;border:1px solid #ccc;overflow-wrap:anywhere}table{border-collapse:collapse}</style><h1>Porównanie dokumentacji</h1><p>Brak wykrytych różnic nie oznacza potwierdzenia zgodności.</p>'+table,encoding='utf-8')
    import pymupdf as fitz
    # Use a font supporting Polish, from matplotlib dependency, and paginate.
    from matplotlib import font_manager
    font=str(font_manager.findfont('DejaVu Sans'))
    pdf=fitz.open()
    for start in range(0,max(1,len(rows)),24):
        pg=pdf.new_page(width=842,height=595);pg.insert_font(fontname='DSFont',fontfile=font)
        pg.insert_text((30,32),'Porównanie dokumentacji – raport zbiorczy',fontname='DSFont',fontsize=15)
        pg.insert_text((30,51),'Brak wykrytych różnic nie jest potwierdzeniem zgodności. Szczegóły: CSV/XLSX/HTML.',fontname='DSFont',fontsize=9)
        for j,r in enumerate(rows[start:start+24]):
            y=76+j*20;line=f'{start+j+1}. {r[0][:46]} | {r[3][:48]}'
            pg.insert_text((30,y),line,fontname='DSFont',fontsize=10)
        pg.insert_text((30,578),f'Strona {start//24+1}',fontname='DSFont',fontsize=9)
    pdf.save(out/'raport.pdf');pdf.close()
    return dict(path=str(out),rows=[dict(zip(('key','old','new','status','pages','note'),r)) for r in rows])
