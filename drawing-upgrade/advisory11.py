"""Advisory analysis; never suppress the original result."""
import re
import cv2,numpy as np
import engine as E

def bom_rows(path,index,cell_rows=None):
    import pymupdf
    out={};ambiguous=set()
    with pymupdf.open(path) as d:
        page = d[index]
        text = page.get_text()
        if not (re.search(r'\b(?:item|pos|position|poz|pozycja|nrpoz)\b', text, re.I)
                and re.search(r'\b(?:qty|quantity|ilość|ilosc|szt|menge|anzahl)\b', text, re.I)):
            return out, ambiguous
        for table in page.find_tables().tables:
            rows=table.extract()
            for i,row in enumerate(rows[:4]):
                keys=[re.sub(r'[^a-z0-9ąćęłńóśźż]','',str(v or '').casefold()) for v in row]
                pos=next((j for j,k in enumerate(keys) if k in ('poz','pozycja','item','pos','position','nrpoz','posno','itemno','positionno')),None)
                qty=next((j for j,k in enumerate(keys) if k in ('qty','quantity','ilość','ilosc','szt','menge','anzahl')),None)
                if pos is None or qty is None:continue
                columns = [(j, ' '.join(v.split())) for j, v in enumerate(row) if v and v.strip()]
                part = next((j for j,k in enumerate(keys) if k in ('partno','partnumber','numerczęści')), None)
                table_rows = table.rows if cell_rows is not None else None
                for row_index,r in enumerate(rows[i+1:], start=i+1):
                    if len(r)<=max(pos,qty) or not re.fullmatch(r'\d+(?:[.,]\d+)?', str(r[qty] or '').strip()):continue
                    key=str(r[pos] or '').strip()
                    if not re.fullmatch(r'\d+[a-zA-Z]?',key) or (part is not None and not str(r[part] or '').strip()):continue
                    if key in out:
                        ambiguous.add(key)
                        n=2
                        while f'{key}#{n}' in out:
                            n+=1
                        key=f'{key}#{n}'
                    if cell_rows is not None:
                        cells = table_rows[row_index].cells
                        cell_rows[key] = [(str(r[j]).strip(), cells[j]) for j,_ in columns
                                          if j < len(r) and cells[j] and r[j]]
                    out[key]={label:' '.join(str(r[j] or '').split()) for j,label in columns if j!=pos and j<len(r)}
                break
    return out,ambiguous

def bom_changes(docs,pages,located_cells=None):
    cell_rows = [{}, {}] if located_cells is not None else [None, None]
    (a,x),(b,y)=[bom_rows(d.path,i,rows) for d,i,rows in zip(docs,pages,cell_rows)]
    if not a or not b:return [],'BOM: brak jednoznacznej tabeli w obu PDF; nie oceniono zgodności.'
    def part_index(rows):
        index = {}
        for pos, fields in rows.items():
            for header, value in fields.items():
                if value and re.sub(r'[^a-ząćęłńóśźż]', '', header.casefold()) in (
                    'partno', 'partnumber', 'numerczęści'
                ):
                    index.setdefault(value.casefold(), []).append(pos)
        return index

    aa, bb = a.copy(), b.copy()
    pa, pb = part_index(aa), part_index(bb)
    linked = [(positions[0],pb[part][0]) for part,positions in pa.items()
              if len(positions) == len(pb.get(part, ())) == 1]
    compared = [(old_pos,new_pos,aa.pop(old_pos),bb.pop(new_pos)) for old_pos,new_pos in linked]
    compared.extend((pos,pos,aa.get(pos, {}),bb.get(pos, {})) for pos in aa.keys()|bb.keys()
                    if pos.split('#')[0] not in x|y)
    result = []
    for old_pos,new_pos,old,new in sorted(compared, key=lambda row: (int(re.match(r'\d+',row[1])[0]),row[1])):
        if located_cells is not None:
            for side,(pos,fields) in enumerate(((old_pos,old),(new_pos,new))):
                if fields:
                    for text,box in cell_rows[side][pos]:
                        located_cells[side].setdefault(text, []).append(box)
        old_pos, new_pos = old_pos.split('#')[0], new_pos.split('#')[0]
        label = 'BOM poz. '+new_pos
        if old_pos != new_pos:
            label = f'BOM poz. {old_pos} → {new_pos}'
            old = {'Pozycja':old_pos, **old}
            new = {'Pozycja':new_pos, **new}
        columns = [k for k in dict.fromkeys((*old, *new)) if old.get(k,'')!=new.get(k,'')]
        if columns:
            status = ('Dodano' if not old else 'Usunięto' if not new
                      else 'Przenumerowano' if old_pos!=new_pos else 'Zmieniono')
            result.append({'field':label,'status':status,
                           'old':' | '.join(f'{k}: {old[k]}' for k in columns if old.get(k)),
                           'new':' | '.join(f'{k}: {new[k]}' for k in columns if new.get(k)),
                           'fields':[dict(name=k,old=old.get(k,''),new=new.get(k,'')) for k in columns]})
    return result,f'BOM: odczytano {len(a)}/{len(b)} pozycji; powtórzone numery pozycji: {len(x|y)}. Odczyt tabeli do weryfikacji.'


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


def view_captions(page):
    """Unique explicit view captions, excluding section callouts without scales."""
    labels = {}
    repeated = set()
    pattern = re.compile(r'^([A-Z][A-Z0-9]{0,3}(?:[-–][A-Z][A-Z0-9]{0,3})?)\s+(\d+)\s*:\s*(\d+)(?:\s*\(.*\))?$')
    lines = [(' '.join(''.join(s['text'] for s in line['spans']).split()), line['bbox'])
             for block in page.get_text('dict', flags=0)['blocks'] for line in block.get('lines', ())]
    for text, box in lines:
        match = pattern.fullmatch(text)
        if not match:
            continue
        label, a, b = match.groups()
        label = label.replace('–','-')
        if label in labels:
            repeated.add(label)
        x,y,u,v = box
        nearby = []
        for desc,(xx,yy,uu,_) in lines:
            if not 0<=yy-v<=max(4,(v-y)*.6) or abs((xx+uu-x-u)/2)>max(6,(v-y)*.75):
                continue
            if pattern.fullmatch(desc) or sum(c.isalpha() for c in desc)<5:
                continue
            nearby.append((yy-v,' '.join(re.findall(r'[^\W_]+',desc.casefold()))))
        description = min(nearby)[1] if nearby else ''
        labels[label] = (f'{a}:{b}',box,description)
    return {k:v for k,v in labels.items() if k not in repeated}


def match_view_captions(a, b):
    """Prefer a unique description over labels that can be reused after renumbering."""
    def by_description(captions):
        grouped = {}
        for label,(_,_,desc) in captions.items():
            if desc:
                grouped.setdefault(desc, []).append(label)
        return grouped

    left,right = by_description(a),by_description(b)
    pairs = [(aa[0],right[desc][0],True) for desc,aa in left.items()
             if len(aa)==len(right.get(desc,()))==1]
    used_a = {x for x,_,_ in pairs}
    used_b = {y for _,y,_ in pairs}
    for label in sorted((a.keys() & b.keys()) - used_a - used_b):
        da,db = a[label][2],b[label][2]
        if not da or not db or da==db:
            pairs.append((label,label,bool(da and da==db)))
    return pairs


def pdf_content_annotations(docs, pages):
    import pymupdf
    captions, welds, statuses = [], [], []
    for d, index in zip(docs, pages):
        with pymupdf.open(d.path) as pdf:
            page = pdf[index]
            captions.append(view_captions(page))
            welds.append(set(re.findall(r'\bW\d{3,5}\b', page.get_text())))
            title = page.get_text(clip=(0,page.rect.height*.75,page.rect.width,page.rect.height))
            status = re.search(r'\bR(?:\d+\s+Released\s+for\s+Production|\s*-\s*For\s+Review)\b', title, re.I)
            statuses.append(' '.join(status[0].split()) if status else '')

    aa, bb = captions
    result = []
    for left,right,_ in match_view_captions(aa,bb):
        label = left if left==right else f'{left} → {right}'
        if left!=right:
            result.append({'field':'Oznaczenie widoku','old':left,'new':right})
        if aa[left][0]!=bb[right][0]:
            result.append({'field':f'Skala widoku {label}','old':aa[left][0],'new':bb[right][0]})
    if all(statuses) and statuses[0]!=statuses[1]:
        result.append({'field':'Status rewizji w tabliczce','old':statuses[0],'new':statuses[1]})
    old, new = welds
    if old != new:
        result.append({'field':'Identyfikatory spoin na arkuszu',
                       'old':', '.join(sorted(old-new)), 'new':', '.join(sorted(new-old))})
    return result


def named_view_pairs(docs, pages, images, excludes, allow_scale, regions_by_side):
    """Propose uniquely captioned, geometrically plausible non-overlapping views."""
    import pymupdf
    import views

    matches, caption_sets = [], []
    for doc, index, image, skip, regions in zip(docs, pages, images, excludes, regions_by_side):
        with pymupdf.open(doc.path) as pdf:
            page = pdf[index]
            captions = view_captions(page)
            caption_sets.append(captions)
            h, w = image.shape
            factor = np.array([w/page.rect.width, h/page.rect.height])
            labels = {}
            for name,(scale,bbox,_) in captions.items():
                pt = pymupdf.Point((bbox[0]+bbox[2])/2,(bbox[1]+bbox[3])/2) * page.rotation_matrix
                labels[name] = (scale, np.array([pt.x,pt.y])*factor)
        found = {}
        for r in regions:
            x,y,u,v = r
            if any(views.overlap(r,other) for other in skip):
                continue
            inside = [name for name,(_,p) in labels.items() if x<=p[0]<u and y<=p[1]<v]
            if len(inside)==1:
                found[inside[0]] = (r, labels[inside[0]][0])
        # Large components can merge adjacent panels through their annotation lines.
        # Try a bounded window below a caption, limited by neighboring captions.
        for name,(scale,point) in labels.items():
            if name in found:
                continue
            x,y = point
            left,right = x-w*.10,x+w*.10
            bottom = y+h*.145
            for other,(_,q) in labels.items():
                if name==other:
                    continue
                qx,qy=q
                if abs(qy-y)<h*.06:
                    if qx<x:
                        left=max(left,(x+qx)/2)
                    elif qx>x:
                        right=min(right,(x+qx)/2)
                elif qy>y and abs(qx-x)<w*.085:
                    bottom=min(bottom,qy-h*.015)
            for (u,v,uu,vv),_ in found.values():
                if vv<=y or v>=bottom:
                    continue
                if x>=uu:
                    left=max(left,uu)
                elif x<u:
                    right=min(right,u)
            r=(max(0,int(left)),max(0,int(y-h*.015)),min(w,int(right)),min(h,int(bottom)))
            if r[2]-r[0]>=40 and r[3]-r[1]>=40 and not any(views.overlap(r,other) for other in skip):
                found[name]=(r,scale)
        matches.append(found)
    aa, bb = matches
    out=[]
    for left,right,description_match in match_view_captions(*caption_sets):
        if left not in aa or right not in bb:
            continue
        a, scale_a=aa[left]
        b, scale_b=bb[right]
        scaled = scale_a!=scale_b
        crops = [views.crop(im,r) for im,r in zip(images,(a,b))]
        factor = min(1.,500/max(max(c.shape) for c in crops))
        small = [cv2.resize(c,None,fx=factor,fy=factor,interpolation=cv2.INTER_AREA)
                 if factor<1 else c for c in crops]
        _, quality, _ = E.align(*small,local=True,allow_scale=allow_scale or scaled)
        confirmed_geometry = quality >= (.52 if scaled else .60)
        if confirmed_geometry or description_match:
            label = left if left==right else f'{left} → {right}'
            out.append((a,b,float(quality),label,scaled,not confirmed_geometry,left,right))
    def trim_margin(rect, used):
        area = lambda r: max(0,r[2]-r[0])*max(0,r[3]-r[1])
        original = area(rect)
        for other in used:
            if not views.overlap(rect,other):
                continue
            x,y,u,v = rect
            X,Y,U,V = other
            rect = max(((x,y,min(u,X),v),(max(x,U),y,u,v),
                        (x,y,u,min(v,Y)),(x,max(y,V),u,v)),key=area)
            if area(rect)<.84*original:
                return None
        return rect

    accepted=[]
    for candidate in sorted(out,key=lambda item:(item[5],-item[2])):
        if candidate[5]:
            # Remove small overlaps from the suggested margins only. These crops
            # still require explicit confirmation before they mask sheet regions.
            adjusted = [trim_margin(candidate[i],[p[i] for p in accepted]) for i in range(2)]
            if None not in adjusted:
                accepted.append((*adjusted,*candidate[2:]))
        elif not any(views.overlap(candidate[i],other[i]) for other in accepted for i in range(2)):
            accepted.append(candidate)
    unmatched = [[k for k in captions if k not in {p[6+i] for p in accepted}]
                 for i,captions in enumerate(caption_sets)]
    return [p[:6] for p in accepted],unmatched


def title_block_markers(docs, pages, images):
    """Locate a DWG reference in a numbered title block, for proposals only."""
    import pymupdf
    from session10 import pdf_sheet_key

    markers = []
    for doc, index, image in zip(docs, pages, images):
        with pymupdf.open(doc.path) as pdf:
            page = pdf[index]
            key = pdf_sheet_key(page)
            pts = page.search_for(key[0]) if key else []
            h,w = image.shape
            points = []
            for rect in pts:
                p = (rect.tl + rect.br) * .5 * page.rotation_matrix
                if p.y > page.rect.height * .75:
                    points.append((p.x*w/page.rect.width, p.y*h/page.rect.height))
            markers.append(points)
    return markers


def moved_view_candidates(paths, page_pairs):
    """Find unique descriptive captions on different sheets."""
    import pymupdf

    def index(path):
        found = {}
        with pymupdf.open(path) as pdf:
            if len(pdf)>60:
                raise ValueError('Limit: 60 stron na dokument.')
            for page in pdf:
                for label,(_,rect,description) in view_captions(page).items():
                    if description:
                        found.setdefault(description,[]).append((page.number,label,list(pymupdf.Rect(rect)*page.rotation_matrix)))
        return found

    a,b = map(index, paths)
    expected = {p['a']:p['b'] for p in page_pairs}
    out = []
    for key in a.keys() & b.keys():
        if len(a[key])!=1 or len(b[key])!=1:
            continue
        pa,la,ra = a[key][0]
        pb,lb,rb = b[key][0]
        if expected.get(pa)==pb:
            continue
        out.append(dict(a=pa,b=pb,old=la,new=lb,rects=[ra,rb]))
    return sorted(out,key=lambda item:(item['a'],item['b'],item['old']))
