"""0.12 non-destructive display layers, technical hints and review report."""
import csv,math,re
from pathlib import Path
import numpy as np
import engine as E

def colored(a,b):
    if a.shape!=b.shape:raise ValueError('Warstwy mają różne rozmiary.')
    A=E.ink(a).astype(bool);B=E.ink(b).astype(bool)
    out=np.full((*a.shape,3),255,np.uint8)
    out[A&B]=(105,105,105);out[A&~B]=(225,70,42);out[B&~A]=(25,90,220)
    return out

def technical_hint(c):
    """Only explicit paired annotations. A diameter label is not proof of a hole."""
    a,b=c.get('old',''),c.get('new','')
    if not isinstance(a,str) or not isinstance(b,str) or not a or not b:return None
    def val(t,rx):
        m=re.fullmatch(rx,t.strip(),re.I)
        return float(m.group(1).replace(',','.')) if m else None
    num=r'([0-9]+(?:[.,][0-9]+)?)'
    for label,rx in [('średnicy (opis)',r'(?:Ø|⌀|%%c)\s*'+num+r'(?:\s*[Hh]\d+)?'),('promienia (opis)',r'R\s*'+num),('chropowatości (Ra)',r'Ra\s*'+num),('spoiny (a / z)',r'[az]\s*'+num)]:
        x,y=val(a,rx),val(b,rx)
        if x is not None and y is not None and x!=y:
            if label.startswith('spoiny') and a.strip()[0].casefold()!=b.strip()[0].casefold():continue
            return dict(label='Możliwa zmiana '+label,delta=y-x,old=x,new=y,advisory=True)
    return None

def review_entries(data,reviewed,comments):
    out=[]
    for i,r in enumerate(data['results']):
        for j,c in enumerate(r['changes']):
            k=f'{i}:{j}'
            comment=str(comments.get(k,'')).strip()[:1000]
            out.append(dict(result=i,index=j,name=r['name'],type=c['type'],checked=bool(reviewed.get(k,False)),comment=comment))
    return out

def review_report(out,data,cache,reviewed,comments):
    import pymupdf as fitz
    import csv
    from advanced import safe_cell
    from matplotlib import font_manager
    entries=review_entries(data,reviewed,comments)
    with (out/'weryfikacja.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f,delimiter=';');w.writerow(['Wynik','Nr','Rodzaj','Sprawdzono','Komentarz'])
        for e in entries:w.writerow([safe_cell(e['name']),e['index']+1,safe_cell(e['type']),'TAK' if e['checked'] else 'NIE',safe_cell(e['comment'])])
    font=str(font_manager.findfont('DejaVu Sans'))
    pdf=fitz.open()
    for i,r in enumerate(data['results']):
        pg=pdf.new_page(width=842,height=595);pg.insert_font(fontname='DSFont',fontfile=font)
        pg.insert_text((24,26),f'{i+1}. {r["name"][:100]}',fontname='DSFont',fontsize=13)
        pg.insert_text((24,44),'Podgląd zmian – nie jest zatwierdzonym rysunkiem produkcyjnym.',fontname='DSFont',fontsize=9)
        z=min(794/max(1,r['width']),500/max(1,r['height']));x=(842-r['width']*z)/2;y=65+(500-r['height']*z)/2
        pg.insert_image(fitz.Rect(x,y,x+r['width']*z,y+r['height']*z),filename=str(cache/f'result_{i}.png'))
        for e in (v for v in entries if v['result']==i):
            c=r['changes'][e['index']];box=fitz.Rect(x+c['x']*z,y+c['y']*z,x+(c['x']+c['w'])*z,y+(c['y']+c['h'])*z)
            if box.is_empty:continue
            ann=pg.add_rect_annot(box)
            ann.set_colors(stroke=(.13,.55,.3) if e['checked'] else (.75,.52,.06))
            ann.set_border(width=.9,dashes=[3,2]);ann.set_info(title=f'Zmiana {e["index"]+1}',content=e['type']+'\n'+('Sprawdzono' if e['checked'] else 'Do sprawdzenia')+'\n'+e['comment']);ann.update()
        pg.insert_text((24,582),f'Wynik {i+1}/{len(data["results"])} | komentarze dostępne w adnotacjach i CSV.',fontname='DSFont',fontsize=9)
    if not len(pdf):pdf.new_page()
    pdf.save(out/'raport_zmian.pdf',deflate=True);pdf.close()


def circle_data(doc,page):
    """Native planar CAD circles in WCS; no guesses about feature type."""
    from ezdxf import disassemble,units
    drawing=E.read_cad(doc.path);unit=int(drawing.units)
    if unit not in range(1,21):return None
    scale=units.conversion_factor(unit,4);out=[]
    for ent in disassemble.recursive_decompose(drawing.layout(doc.pages[page])):
        if ent.dxftype()!='CIRCLE':continue
        n=ent.dxf.extrusion
        if abs(n.x)>1e-8 or abs(n.y)>1e-8 or abs(abs(n.z)-1)>1e-8:continue
        c=ent.ocs().to_wcs(ent.dxf.center)
        p=np.array([c.x,c.y,c.z],float)*scale;r=float(ent.dxf.radius)*scale
        if r>0 and np.isfinite(p).all() and math.isfinite(r):out.append((p,2*r,str(ent.dxf.layer)))
        if len(out)>1500:return None
    return out

def circle_changes(docs,pages,tol):
    a,b=[circle_data(d,p) for d,p in zip(docs,pages)]
    if a is None or b is None:return [],'Okręgi CAD: nieznane jednostki lub limit liczby okręgów; nie oceniono.'
    if not a or not b:return [],''
    p=np.asarray([v[0] for v in a]);q=np.asarray([v[0] for v in b])
    d=np.sqrt(np.sum((p[:,None,:]-q[None,:,:])**2,axis=2))
    diam=np.abs(np.asarray([v[1] for v in a])[:,None]-np.asarray([v[1] for v in b])[None,:])
    layer=np.equal(np.asarray([v[2] for v in a])[:,None],np.asarray([v[2] for v in b])[None,:])
    unchanged=(d<=tol)&(diam<=tol)&layer
    # All coincident equal circles, including duplicated ones, are excluded from matching.
    available=(~unchanged.any(1))[:,None]&(~unchanged.any(0))[None,:]&layer
    pairs=(d<=tol)&(diam>tol)&available
    out=[]
    for i,j in zip(*np.nonzero(pairs)):
        if pairs[i].sum()!=1 or pairs[:,j].sum()!=1:continue
        # Reject unmatched concentric alternatives, not only alternate diameter changes.
        x,old,_=a[i];_,new,_=b[j]
        loc=f'X {x[0]:.4g}, Y {x[1]:.4g}, Z {x[2]:.4g}'
        out.append(dict(field='Okrąg CAD – możliwa zmiana średnicy • '+loc,old=f'Ø{old:.8g} mm',new=f'Ø{new:.8g} mm (Δ {new-old:+.8g} mm)'))
    return out,('Okręgi CAD: zgodny środek WCS, jednoznaczne dopasowanie i jawne jednostki; nie przesądza, czy okrąg jest otworem.' if out else '')
