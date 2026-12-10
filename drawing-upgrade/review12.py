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


def nearby_label_pairs(left, right):
    """Match mutually closest compatible labels with a three-pixel ambiguity margin."""
    # Sorted X positions bound each search to a strip around the old label.
    order = np.argsort([point[0] for _, point, _ in right])
    points = np.array([right[i][1] for i in order])
    xs = points[:, 0]
    best_left = [[math.inf, math.inf, None] for _ in left]
    best_right = [[math.inf, math.inf, None] for _ in right]

    def consider(best, distance, index):
        if distance < best[0]:
            best[:] = distance, best[0], index
        elif distance < best[1]:
            best[1] = distance

    for ai, (a, point, direction) in enumerate(left):
        radius = max(10, a['size'] * 1.25)
        first = xs.searchsorted(point[0] - radius)
        last = xs.searchsorted(point[0] + radius, side='right')
        distances = np.linalg.norm(points[first:last] - point, axis=1)
        for offset in np.flatnonzero(distances <= radius):
            bi = order[first + offset]
            b, _, other = right[bi]
            cosine = abs(direction @ other) / max(1e-9, np.linalg.norm(direction) * np.linalg.norm(other))
            if cosine > .97 and a['color'] == b['color'] and abs(a['size'] / b['size'] - 1) < .35:
                distance = distances[offset]
                consider(best_left[ai], distance, bi)
                consider(best_right[bi], distance, ai)

    for ai, (distance, alternate, bi) in enumerate(best_left):
        if bi is None:
            continue
        _, reverse_alternate, reverse_index = best_right[bi]
        if reverse_index == ai and min(alternate, reverse_alternate) >= distance + 3:
            yield left[ai][0], right[bi][0]


def located_pdf_changes(docs, pages, images, rasters, pairs, ignores, bom_cells=None):
    """Match native numeric spans in aligned coordinates and locate weld IDs."""
    import pymupdf as fitz

    numbers = re.compile(r'(?:[Ø⌀R]\s*)?\d+(?:[.,]\d+)?')
    welds = re.compile(r'\bW\d{3,5}\b')
    weld_size = re.compile(r'[az]\s*\d+(?:[.,]\d+)?',re.I)
    sides, units = [], []
    for doc, index, image in zip(docs, pages, images):
        with fitz.open(doc.path) as pdf:
            page = pdf[index]
            factors = np.array([image.shape[1]/page.rect.width,image.shape[0]/page.rect.height])
            units.append(bool(re.search(r'(?:Measure|Jednostka)\s*:\s*mm\b', page.get_text(), re.I)))
            cells = bom_cells[len(sides)] if bom_cells else {}
            rotation = page.rotation_matrix
            axes = np.array([[rotation.a, rotation.c], [rotation.b, rotation.d]])
            spans = []
            for block in page.get_text('dict',flags=0)['blocks']:
                for line in block.get('lines',()):
                    direction = (axes @ line['dir']) * factors
                    for span in line['spans']:
                        text = span['text'].strip()
                        tags = welds.findall(text)
                        if not tags and not numbers.fullmatch(text) and not weld_size.fullmatch(text):
                            continue
                        rect = fitz.Rect(span['bbox'])*page.rotation_matrix
                        midpoint = (rect.tl + rect.br) * .5
                        if not tags and any(midpoint in fitz.Rect(cell) for cell in cells.get(text, ())):
                            continue
                        center = np.array(midpoint)*factors
                        spans.append(dict(text=text,tags=tags,rect=list(rect),center=center,
                                          size=span['size'],color=span['color'],direction=direction))
            sides.append(spans)

    out = []
    def record(a,b,category,old,new):
        out.append(dict(category=category,old=old,new=new,
                        rects=[a['rect'] if a else None,b['rect'] if b else None]))

    for i,result in enumerate(rasters):
        candidates = []
        for j,(spans,matrix) in enumerate(zip(sides,(result.transform_a,result.transform_b))):
            region = pairs[i-1][j] if i else None
            excluded = [] if region else ignores[j]+[p[j] for p in pairs]
            def inside(point,r):
                return r[0]<=point[0]<r[2] and r[1]<=point[1]<r[3]
            origin = region[:2] if region else (0,0)
            candidates.append([(s,matrix[:,:2]@(s['center']-origin)+matrix[:,2],
                                matrix[:,:2]@s['direction']) for s in spans
                               if not s['tags'] and (not region or inside(s['center'],region))
                               and not any(inside(s['center'],r) for r in excluded)])
        aa,bb = candidates
        if not aa or not bb:
            continue
        for a,b in nearby_label_pairs(aa,bb):
            x,y = a['text'],b['text']
            if x==y or re.sub(r'[\d.,\s]','',x)!=re.sub(r'[\d.,\s]','',y):
                continue
            va,vb = [float(re.search(r'\d+(?:[.,]\d+)?',t)[0].replace(',','.')) for t in (x,y)]
            joint=bool(weld_size.fullmatch(x) and weld_size.fullmatch(y))
            if not max(va,vb) or abs(va-vb)/max(va,vb)>(.65 if joint else .35):
                continue
            # PDF has drawn labels. Their association is advisory.
            suffix=' mm' if not joint and all(units) else ''
            record(a,b,'Możliwa zmiana opisu spoiny' if joint else 'Możliwy wymiar',x+suffix,y+suffix)
    aw,bw=({tag:s for s in side for tag in s['tags']} for side in sides)
    for tag in sorted(aw.keys()^bw.keys()):
        record(aw.get(tag),bw.get(tag),'Oznaczenie spoiny',tag if tag in aw else '',tag if tag in bw else '')
    return out


def revision_excerpt(docs, rects):
    """Render two marked PDF fragments at their respective source locations."""
    import pymupdf as fitz
    from session10 import fingerprint
    fragments=[]
    for spec, bounds, fallback in zip(docs,rects,reversed(rects)):
        if spec.get('fingerprint') and fingerprint(spec['path'])!=spec['fingerprint']:
            raise ValueError('Plik źródłowy zmienił się. Porównaj ponownie.')
        with fitz.open(spec['path']) as pdf:
            page=pdf[int(spec['page'])]
            box=fitz.Rect(bounds or fallback)
            margin=max(35,min(95,max(box.width,box.height)*1.8))
            clip=fitz.Rect(box.x0-margin,box.y0-margin,box.x1+margin,box.y1+margin)&page.rect
            if clip.is_empty or clip.is_infinite:
                raise ValueError('Brak fragmentu w granicach arkusza.')
            if bounds:
                page.draw_rect(box*page.derotation_matrix,color=(.9,.2,.1),width=1)
            scale=min(3,700/max(clip.width,clip.height))
            fragments.append(page.get_pixmap(matrix=fitz.Matrix(scale,scale),clip=clip,alpha=False).tobytes('png'))
    return fragments


def revision_pdf(folder, entries):
    import pymupdf as fitz
    from matplotlib import font_manager
    path = Path(folder)
    if not path.is_dir() or not entries or len(entries)>100:
        raise ValueError('Wybierz folder i od 1 do 100 zmian do raportu.')
    font=Path(font_manager.findfont('DejaVu Sans')).read_bytes()
    with fitz.open() as pdf:
        for entry in entries:
            pg=pdf.new_page(width=842,height=595)
            pg.insert_font(fontname='DSFont',fontbuffer=font)
            a,b=entry['docs']
            pg.insert_text((28,32),f"Arkusz A {a['page']+1} / B {b['page']+1}",fontname='DSFont',fontsize=15)
            pg.insert_textbox((28,50,814,115),entry['description'][:250],fontname='DSFont',fontsize=12)
            for i,src in enumerate(revision_excerpt(entry['docs'],entry['rects'])):
                x=28+i*400
                pg.insert_text((x,130),('A · Stara rewizja','B · Nowa rewizja')[i],fontname='DSFont',fontsize=11)
                pg.insert_image((x,145,x+386,558),stream=src)
            if None in entry['rects']:
                pg.insert_text((28,580),'Po stronie bez oznaczenia pokazano okolicę tej samej pozycji arkusza.',
                               fontname='DSFont',fontsize=9)
        for i in range(1,10000):
            target=path/('Raport-rewizji.pdf' if i==1 else f'Raport-rewizji-{i}.pdf')
            try:
                with target.open('xb') as f:
                    f.write(pdf.tobytes(deflate=True))
                return target
            except FileExistsError:
                continue
    raise ValueError('Brak wolnej nazwy raportu.')


def removed_diagonals(image):
    """Recognize converging diagonal segments in the removed-pixel mask."""
    import cv2

    h,w = image.shape[:2]
    width = min(h,w)
    if width<80:
        return 0
    rgb=image.astype(np.int16)
    removed=((rgb[:,:,0]-rgb[:,:,1]>24)&(rgb[:,:,0]-rgb[:,:,2]>32)).astype(np.uint8)
    segments=cv2.HoughLinesP(removed,1,np.pi/180,max(18,int(width*.055)),
                            minLineLength=int(width*.13),maxLineGap=max(4,int(width*.025)))
    if segments is None:
        return 0
    lines=[]
    for x,y,u,v in segments[:160,0]:
        direction=np.array([u-x,v-y],float)
        norm=np.linalg.norm(direction)
        if norm:
            angle=float(np.degrees(np.arctan2(direction[1],direction[0]))%180)
            lines.append((np.array([x,y],float),direction,norm,angle))
    maximum=0
    for i,(p,u,_,a) in enumerate(lines):
        for q,v,_,b in lines[i+1:]:
            if min(abs(a-b),180-abs(a-b))<25:
                continue
            t,s=np.linalg.solve(np.column_stack((u,-v)),q-p)
            if not (-.08<=t<=1.08 and -.08<=s<=1.08):
                continue
            point=p+t*u
            directions=[]
            for origin,direction,norm,angle in lines:
                dx,dy=point-origin
                offset=abs(direction[0]*dy-direction[1]*dx)/norm
                distance=(point-origin)@direction/(norm*norm)
                if offset<=5 and -.08<=distance<=1.08 and all(min(abs(angle-other),180-abs(angle-other))>=16 for other in directions):
                    directions.append(angle)
            maximum=max(maximum,len(directions))
    return maximum
