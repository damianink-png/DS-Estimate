"""Local session helpers, alignment proofs and independent comparison layers.
SPDX-License-Identifier: AGPL-3.0-only
"""
from pathlib import Path
import hashlib,json,os,tempfile,math,re
import cv2,numpy as np
from PIL import Image
import engine as E

def fingerprint(path):
    p=Path(path).resolve()
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def cached_render(spec,dpi,cache):
    path=Path(spec['path']).resolve();page=int(spec.get('page',0));digest=fingerprint(path)
    key=hashlib.sha256(f'{digest}|{path.suffix.lower()}|{page}|{dpi}|renderer-1'.encode()).hexdigest()
    root=Path(cache)/'render-cache';root.mkdir(parents=True,exist_ok=True)
    file=root/(key+'.png');meta=root/(key+'.json')
    try:
        info=json.loads(meta.read_text(encoding='utf-8'))
        with Image.open(file) as im:arr=np.asarray(im.convert('L')).copy()
        if info['shape']!=list(arr.shape):raise ValueError('bad cache')
        os.utime(file,None);os.utime(meta,None)
        return E.Document(path,info['pages'],info['kind']),arr
    except (OSError,ValueError,KeyError):pass
    d=E.open_document(path)
    if not 0<=page<len(d.pages):raise ValueError('Nieprawidłowa strona / układ.')
    im=d.render(page,dpi)
    if fingerprint(path)!=digest:raise ValueError('Plik zmienił się podczas odczytu. Wczytaj ponownie.')
    temp=root/(key+'.tmp')
    Image.fromarray(im).save(temp,format='PNG');os.replace(temp,file)
    meta.write_text(json.dumps(dict(pages=d.pages,kind=d.kind,shape=list(im.shape)),ensure_ascii=False),encoding='utf-8')
    # Session-only disk cache, capped at 256 MiB or 32 pages.
    files=sorted(root.glob('*.png'),key=lambda f:f.stat().st_mtime,reverse=True);total=0
    for i,p in enumerate(files):
        total+=p.stat().st_size
        if i>=32 or total>256*1024**2:
            p.unlink(missing_ok=True);p.with_suffix('.json').unlink(missing_ok=True)
    return d,im

def exact_translation(a,b):
    """Prove exact identity of grayscale ink bounding boxes. No tolerance/scale.
    Safe fast path only if complete content matches; any change -> normal algorithm.
    """
    if a.shape==b.shape and np.array_equal(a,b):return E.shift(0,0),1.,'szybki test identyczności pikseli'
    # Include antialiasing and faint non-white pixels, not just thresholded contours.
    def crop(im):
        m=(im!=255).astype(np.uint8)
        x,y,w,h=cv2.boundingRect(m)
        if not w or not h:return None,None
        return (x,y),im[y:y+h,x:x+w]
    pa,A=crop(a);pb,B=crop(b)
    if A is not None and B is not None and A.shape==B.shape and np.array_equal(A,B):
        return E.shift(pa[0]-pb[0],pa[1]-pb[1]),1.,'potwierdzone dokładne przesunięcie'
    # Exact quarter-turn proof on cropped content. Only use if every pixel matches;
    # reconstruct the full B -> A affine matrix, including the original crop origins.
    if A is not None and B is not None:
        h,w=B.shape
        matrices=(None,np.array([[0.,1.,0.],[-1.,0.,w-1.]]),
                  np.array([[-1.,0.,w-1.],[0.,-1.,h-1.]]),
                  np.array([[0.,-1.,h-1.],[1.,0.,0.]]))
        for k in (1,2,3):
            shape=(w,h) if k%2 else (h,w)
            if A.shape!=shape or not np.array_equal(A,np.rot90(B,k)):continue
            M=matrices[k].copy();M[:,2]+=np.asarray(pa)-M[:,:2]@np.asarray(pb)
            return M,1.,f'potwierdzony dokładny obrót {k*90}°'
    return None

def layer_specs(res,rasters,pairs):
    by_name={r.name:(i,r) for i,r in enumerate(rasters)}
    specs=[]
    for r in res:
        name=r.name
        for prefix in ('Wektor – ','OCR – ','Filtry PDF – ','Filtr skanu – '):
            if name.startswith(prefix):name=name[len(prefix):];break
        match=by_name.get(name)
        if not match:specs.append(None);continue
        i,rr=match
        if rr.image.shape[:2]!=r.image.shape[:2]:specs.append(None);continue
        specs.append(dict(crop=list(pairs[i-1]) if i else None,region=i,
                          matrices=[rr.transform_a.tolist(),rr.transform_b.tolist()],
                          shape=list(rr.image.shape[:2])))
    return specs

def aligned_layers(data,i,cache):
    r=data['results'][i];layer=r.get('layer')
    if not layer:raise ValueError('Brak wspólnego układu obrazu dla tego wyniku. Wybierz wynik rastrowy.')
    meta=data['meta'];imgs=[]
    for j,d in enumerate(meta['docs']):
        if fingerprint(d['path'])!=meta['fingerprints'][j]:raise ValueError('Źródło zmieniło się od analizy. Porównaj ponownie.')
        _,im=cached_render(d,meta['settings']['dpi'],cache)
        if layer['crop']:
            x,y,u,v=layer['crop'][j];im=im[y:v,x:u].copy()
        else:
            im=im.copy()
            for x,y,u,v in meta['ignores'][j]+[p[j] for p in meta['pairs']]:
                im[y:v,x:u]=255
        M=np.asarray(layer['matrices'][j],float);imgs.append(E.warp(im,M,tuple(layer['shape'])))
    return imgs

def save_session(req,cache):
    folder=Path(req['folder']).resolve()
    if not folder.is_dir():raise ValueError('Nieprawidłowy folder.')
    spec=req['spec']; docs=spec.get('docs',[])
    if len(docs)!=2:raise ValueError('Wczytaj dwa rysunki.')
    state={'schema':1,'spec':spec,'fingerprints':[fingerprint(d['path']) for d in docs]}
    base=folder/'DS-sesja.json';n=1
    while base.exists():base=folder/f'DS-sesja-{n}.json';n+=1
    with base.open('x',encoding='utf-8') as f:json.dump(state,f,ensure_ascii=False,indent=2,allow_nan=False)
    return {'path':str(base)}

def load_session(req,cache):
    p=Path(req['path'])
    if p.stat().st_size>1024*1024:raise ValueError('Zbyt duży plik sesji.')
    data=json.loads(p.read_text(encoding='utf-8'))
    spec=data['spec'];docs=spec['docs']
    if data['schema']!=1 or len(docs)!=2 or len(data['fingerprints'])!=2:raise ValueError('Nieznany format sesji.')
    for d,sha in zip(docs,data['fingerprints']):
        if fingerprint(d['path'])!=sha:raise ValueError('Pliki zmieniły się od zapisania sesji; wczytaj ręcznie.')
    return {'spec':spec}

def pdf_sheet_key(page):
    # Read the title block independently of the page's physical order.
    title = page.get_text(clip=page.rect & (0, page.rect.height * .75,
                                           page.rect.width, page.rect.height))
    numbers = set(re.findall(r'(?:\bSheet|\bArkusz)\s*:?\s*(\d+)\s*/\s*\d+', title, re.I))
    drawings = set(re.findall(r'(?<![\w.-])([\w][\w.-]*\.dwg)\b', title.casefold()))
    if len(numbers) == len(drawings) == 1:
        return next(iter(drawings)), int(next(iter(numbers)))
    return None


def page_proposals(paths,cache):
    """Reciprocal unique match, exact embedded-text or exact thumbnail first.
    Ambiguous, added and removed pages remain explicit. No auto-accept."""
    docs=[E.open_document(p) for p in paths]
    if any(len(d.pages)>60 for d in docs):raise ValueError('Limit: 60 stron na dokument.')
    def signatures(d):
        out=[]
        for i in range(len(d.pages)):
            _,im=cached_render(dict(path=str(d.path),page=i),72,cache)
            x,y,w,h=E.bbox(im);a=im[y:y+h,x:x+w]
            small=cv2.resize(a,(64,64),interpolation=cv2.INTER_AREA)
            desc=(small<230).astype(np.uint8)
            text=''
            key=None
            if d.kind=='pdf':
                import pymupdf
                with pymupdf.open(d.path) as pdf:
                    page=pdf[i]
                    raw=page.get_text()
                    text=' '.join(raw.casefold().split())
                    key=pdf_sheet_key(page)
            out.append((desc,text,key))
        return out
    a,b=map(signatures,docs)

    def unique_matches(field, left, right, method):
        def indices(pages, available):
            found = {}
            for i in available:
                key = pages[i][field]
                if key:
                    found.setdefault(key, []).append(i)
            return found
        aa, bb = indices(a, left), indices(b, right)
        return [{'a': group[0], 'b': bb[key][0], 'quality': 1., 'basis': method}
                for key, group in aa.items() if len(group) == len(bb.get(key, ())) == 1]

    remaining_a = list(range(len(a)))
    remaining_b = list(range(len(b)))
    pairs = []
    for field, method in ((2, 'Numer arkusza i plik DWG w tabliczce'), (1, 'Identyczny tekst')):
        matched = unique_matches(field, remaining_a, remaining_b, method)
        pairs.extend(matched)
        used_a = {p['a'] for p in matched}
        used_b = {p['b'] for p in matched}
        remaining_a = [i for i in remaining_a if i not in used_a]
        remaining_b = [j for j in remaining_b if j not in used_b]

    def score(x,y):
        A,t,_=x;B,u,_=y
        if t and t==u:return 1.
        return 2*float((A&B).sum())/max(1,int(A.sum()+B.sum()))

    if remaining_a and remaining_b:
        scores = np.array([[score(a[i], b[j]) for j in remaining_b] for i in remaining_a])
        for i,row in enumerate(scores):
            j=int(row.argmax());q=float(row[j])
            other=max(max(np.delete(row,j),default=0),max(np.delete(scores[:,j],i),default=0))
            if q>=.83 and q-other>=.10 and i==int(scores[:,j].argmax()):
                pairs.append({'a':remaining_a[i],'b':remaining_b[j],'quality':q})
    pairs.sort(key=lambda pair: pair['a'])
    return dict(pairs=pairs,unmatchedA=[i for i in range(len(a)) if i not in {p['a'] for p in pairs}],unmatchedB=[i for i in range(len(b)) if i not in {p['b'] for p in pairs}])


def pdf_annotations(docs,pages):
    """Advisory text-only metadata. Do not equate to graphical symbol recognition."""
    import pymupdf
    fields=[]
    rx={
      'Numer rysunku':r'(?:NR\s+RYSUNKU|DRAWING\s+(?:NO\.?|NUMBER)|ZEICHNUNGSNR\.?)\s*[:#]?\s*([A-Z0-9][A-Z0-9./_-]{2,})',
      'Materiał':r'(?:MATERIAŁ|MATERIAL|WERKSTOFF)\s*[:#]?\s*([A-Z0-9][A-Z0-9.+/_ -]{1,28})',
      'Rewizja':r'(?:REWIZJA|REVISION|REV\.|INDEX)\s*[:#]?\s*([A-Z0-9][A-Z0-9._-]{0,7})',
      'Skala':r'(?:SKALA|SCALE|MASSSTAB)\s*[:#]?\s*(\d+\s*:\s*\d+)'}
    for d,i in zip(docs,pages):
        with pymupdf.open(d.path) as pdf:
            text=pdf[i].get_text()
            info={}
            for name,pattern in rx.items():
                m=re.search(pattern,text,re.I)
                if m:info[name]=m.group(1).strip()
            fields.append(info)
    return [{'field':k,'old':fields[0].get(k,''),'new':fields[1].get(k,'')} for k in sorted(fields[0].keys()|fields[1].keys()) if fields[0].get(k)!=fields[1].get(k)]


def view_transform(pair, points, allow_scale):
    """Validate full-sheet anchors and transform them to the two crop origins."""
    from advanced import manual_transform

    if not isinstance(points, list) or len(points) != 2:
        raise ValueError('Wskaż po dwa punkty na każdym rzucie.')
    local = []
    for (x, y, u, v), anchors in zip(pair, points):
        if not isinstance(anchors, list) or len(anchors) != 2:
            raise ValueError('Wskaż po dwa punkty na każdym rzucie.')
        try:
            coords = np.asarray(anchors, dtype=float)
        except (ValueError, TypeError) as exc:
            raise ValueError('Nieprawidłowe współrzędne punktów.') from exc
        if coords.shape != (2, 2) or not np.isfinite(coords).all() or (
            (coords < [x, y]) | (coords >= [u, v])
        ).any():
            raise ValueError('Punkty muszą leżeć wewnątrz zaznaczenia rzutu.')
        local.append(coords - [x, y])
    return manual_transform(*local, allow_scale)


def view_sheet(data, cache):
    """Render the saved alignment of each pair into one bounded contact sheet."""
    meta = data['meta']
    count = len(meta['pairs'])
    if not count:
        raise ValueError('Brak porównanych par rzutów.')
    images = []
    for doc, digest in zip(meta['docs'], meta['fingerprints']):
        if fingerprint(doc['path']) != digest:
            raise ValueError('Źródło zmieniło się od analizy. Porównaj ponownie.')
        _, image = cached_render(doc, meta['settings']['dpi'], cache)
        images.append(image)
    cols = min(3, count)
    tile_h, tile_w = 540, 760
    sheets = [np.full((((count + cols - 1) // cols) * tile_h, cols * tile_w),
                      235, np.uint8) for _ in images]
    for i, result in enumerate(data['results'][1:count+1]):
        layer = result['layer']
        row, col = divmod(i, cols)
        x0, y0 = col * tile_w, row * tile_h
        h, w = layer['shape']
        scale = min((tile_w - 24) / w, (tile_h - 45) / h, 1)
        shape = (max(1, math.ceil(h * scale)), max(1, math.ceil(w * scale)))
        x1, y1 = x0 + (tile_w - shape[1]) // 2, y0 + 34
        for image, sheet, bounds, matrix in zip(images, sheets, layer['crop'], layer['matrices']):
            x,y,u,v = bounds
            sheet[y1:y1+shape[0],x1:x1+shape[1]] = E.warp(image[y:v,x:u], np.asarray(matrix) * scale, shape)
            cv2.putText(sheet, f'Rzut {i+1}', (x0 + 12, y0 + 23),
                        cv2.FONT_HERSHEY_SIMPLEX, .6, 60, 1, cv2.LINE_AA)
    return sheets
