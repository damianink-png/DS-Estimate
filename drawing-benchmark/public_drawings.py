"""Public engineering drawing pilot. Actual CAD/PDF files + controlled raster mutations.
No third-party executable code is run. Real revision pairs are exploratory, not labeled ground truth."""
import csv,hashlib,json,math,os,subprocess,tempfile,time,urllib.request
from pathlib import Path
import cv2,numpy as np
from PIL import Image
import engine as E
from bridge import process

OUT=Path(os.environ.get('DS_PUBLIC_OUT','../public-results')).resolve();OUT.mkdir(parents=True,exist_ok=True)
WORK=Path(tempfile.mkdtemp(prefix='public-drawings-'));rows=[]
SOURCES=[
('VoronDesign/Voron-Trident','7fcb3257a3063225934d9608f82037aa6587d844','Drawings_DXFs/Panels/250_deck.dxf'),
('VoronDesign/Voron-Trident','7fcb3257a3063225934d9608f82037aa6587d844','Drawings_DXFs/Panels/300_deck.dxf'),
('VoronDesign/Voron-Trident','7fcb3257a3063225934d9608f82037aa6587d844','Drawings_DXFs/Panels/300_rear.dxf'),
('VoronDesign/Voron-2','7b32e405f0719881cca782500c822e01e3b16bf2','Drawing_DXFs/Panels/Deck_Panel.PDF'),
('VoronDesign/Voron-2','7b32e405f0719881cca782500c822e01e3b16bf2','Drawing_DXFs/Panels/Bottom_Panel.pdf'),
('VoronDesign/Voron-2','7b32e405f0719881cca782500c822e01e3b16bf2','Drawing_DXFs/Panels/Back_Panel.pdf'),
]
ROBOT_REPO='openAMRobot/openamr-platform-hw'
ROBOT_REF='54ebd606e50236dd448776f159b2a7448c95406f'
ROBOT_PARTS=['MMP.00.00.00.001 Front panel','MMP.00.00.00.002 Back panel','MMP.00.00.00.003 Side panel','MMP.01.00.00.001 Cover','MMP.01.00.00.002 Cover flange','MMP.02.00.00.001 Base']
ROBOT_FILES=[(ROBOT_REPO,ROBOT_REF,'mechanical/cad/production_files/'+name+ext) for name in ROBOT_PARTS for ext in ('.DXF','.PDF')]
SOURCES.extend(ROBOT_FILES)
def fetch(repo,ref,path):
    from urllib.parse import quote
    url=f'https://raw.githubusercontent.com/{repo}/{ref}/{quote(path)}'
    with urllib.request.urlopen(url,timeout=45) as r:
        data=r.read(15*1024**2+1)
    if len(data)>15*1024**2 or data.startswith(b'version https://git-lfs'):raise ValueError('File limit or LFS pointer')
    dest=WORK/f'{len(list(WORK.glob("source-*"))):03d}-unused'
    dest=WORK/f'source-{hashlib.sha256(url.encode()).hexdigest()[:12]}{Path(path).suffix.lower()}'
    dest.write_bytes(data);return dest,url,hashlib.sha256(data).hexdigest()
def compare(a,b,auto=True):
    t=time.perf_counter();r=E.compare(a,b,auto=auto,tolerance=1,min_pixels=1);ms=(time.perf_counter()-t)*1000
    return r,round(ms,2)
def append(source,case,status,**kw):
    rows.append(dict(source=source,case=case,status=status,**kw));print(json.dumps(rows[-1],ensure_ascii=True),flush=True)
def report(source,case,r,ms,passed,**kw):
    append(source,case,'PASS' if passed else 'FAIL',added=r.added,removed=r.removed,ms=ms,method=r.method,**kw)
def pilot(path,url,digest):
    doc=E.open_document(path);im=doc.render(0,100)
    # Preserve full drawing including all border content with 30 px margin.
    a=np.pad(im,30,constant_values=255)
    r,ms=compare(a,a.copy());report(url,'identical raster',r,ms,r.added+r.removed==0,sha256=digest)
    b=E.warp(a,E.shift(13,-9),a.shape)
    r,ms=compare(a,b);report(url,'exact translation',r,ms,r.added+r.removed==0,sha256=digest)
    # Exact rotations are known ground truth, without interpolation.
    for k in (1,2,3):
        b=np.pad(np.rot90(a,k),((9,17),(13,4)),constant_values=255)
        r,ms=compare(a,b);report(url,f'exact rotation {k*90}',r,ms,r.added+r.removed==0,sha256=digest)
    # Controlled addition in a provably blank area; original design is not redistributed.
    m=E.ink(a);dt=cv2.distanceTransform(1-m,cv2.DIST_L2,5)
    dt[:45]=0;dt[-45:]=0;dt[:,:45]=0;dt[:,-45:]=0
    _,dist,_,(x,y)=cv2.minMaxLoc(dt)
    rad=min(15,int(dist)-5)
    if rad<4:append(url,'controlled circle','SKIP',reason='No suitable blank ROI')
    else:
        b=a.copy();cv2.circle(b,(x,y),rad,0,2)
        r,ms=compare(a,b,False)
        roi=[x-rad-5,y-rad-5,x+rad+6,y+rad+6]
        hit=any(min(c['x']+c['w'],roi[2])>max(c['x'],roi[0]) and min(c['y']+c['h'],roi[3])>max(c['y'],roi[1]) for c in r.changes)
        report(url,'controlled added circle',r,ms,hit and r.added>0 and r.removed==0,sha256=digest,roi=roi)
        r,ms=compare(b,a,False)
        report(url,'controlled removed circle',r,ms,r.removed>0 and r.added==0,sha256=digest,roi=roi)
        # Multiple different translations, retaining the whole source image.
        for dx,dy in ((-8,11),(18,7),(-15,-13)):
            moved=E.warp(b,E.shift(dx,dy),b.shape)
            r,ms=compare(a,moved)
            # Known addition should remain and false removals should be zero.
            report(url,f'added circle + translation {dx},{dy}',r,ms,r.added>0 and r.removed==0,sha256=digest,roi=roi)
    # Reproducible robustness matrix: 60 rigid transforms per actual source,
    # 24 controlled edit cases per source if the blank region is large enough.
    # These are variants of the same six public drawings, not 500 independent drawings.
    if os.environ.get('DS_EXTENDED','1')=='1' and 'VoronDesign' in url:
        for k in range(4):
            for j in range(15):
                dy=5+j;dx=21-j
                rot=np.ascontiguousarray(np.rot90(a,k))
                moved=np.pad(rot,((dy,25-dy),(dx,25-dx)),constant_values=255)
                r,ms=compare(a,moved)
                report(url,f'matrix rigid k={k} dx={dx} dy={dy}',r,ms,r.added+r.removed==0,sha256=digest)
        for radius in range(4,16):
            if radius>dist-5:
                append(url,f'matrix circle radius {radius}','SKIP',reason='No suitable blank ROI')
                continue
            edited=a.copy();cv2.circle(edited,(x,y),radius,0,2)
            r,ms=compare(a,edited,False)
            report(url,f'matrix add circle radius {radius}',r,ms,r.added>0 and r.removed==0,sha256=digest)
            r,ms=compare(edited,a,False)
            report(url,f'matrix remove circle radius {radius}',r,ms,r.removed>0 and r.added==0,sha256=digest)
    # Full application bridge on unmodified real PDF/DXF: raster + native vector.
    t=time.perf_counter()
    d=process({'op':'compare','docs':[{'path':str(path),'page':0}]*2,'settings':{'dpi':100,'auto':False}},WORK/'cache')
    vector=[x for x in d['results'] if x['unit']=='obiekty']
    passed=bool(vector) and all(x['added']+x['removed']==0 for x in d['results'])
    append(url,'identical full bridge','PASS' if passed else 'FAIL',ms=round((time.perf_counter()-t)*1000,2),sha256=digest,results=[{'name':x['name'],'added':x['added'],'removed':x['removed']} for x in d['results']],note=d['note'])

for repo,ref,path in SOURCES:
    source=f'https://github.com/{repo}/blob/{ref}/{path}'
    try:p,url,digest=fetch(repo,ref,path);pilot(p,url,digest)
    except Exception as e:append(source,'load / compare','FAIL',error=str(e))

# Production PDF and CAD files of the same named part differ in dimensioning and
# layout. Exploratory comparison; no assumption that all geometry is identical.
for part in ROBOT_PARTS:
    try:
        p,u,ha=fetch(ROBOT_REPO,ROBOT_REF,'mechanical/cad/production_files/'+part+'.DXF')
        q,v,hb=fetch(ROBOT_REPO,ROBOT_REF,'mechanical/cad/production_files/'+part+'.PDF')
        d=process({'op':'compare','docs':[{'path':str(x),'page':0} for x in (p,q)],'settings':{'dpi':100,'scale':True}},WORK/'cache')
        results=[{'name':r['name'],'added':r['added'],'removed':r['removed'],'method':r['method']} for r in d['results']]
        paths=[r for r in results if r['name'].startswith('Ścieżki PDF/CAD')]
        append(u,'production PDF/DXF pair','REVIEW' if paths else 'LIMIT',new_source=v,sha256=ha,new_sha256=hb,results=results,note=d['note'])
    except Exception as e:append(part,'production PDF/DXF pair','ERROR',error=str(e))
# Genuine release comparison. Trees only, then fetch at most 12 unique common basenames.
# Same basename is only a candidate, not a human-verified revision identity.
try:
    repo='VoronDesign/Voron-0';old='7b49a35db4f5fb40f4780df213fbce0fd1be2958';new='a0d5d1bc91d1b3bc0af6109384d8704f2bf97d10'
    def tree(ref):
        u=f'https://api.github.com/repos/{repo}/git/trees/{ref}?recursive=1'
        request=urllib.request.Request(u,headers={'Accept':'application/vnd.github+json','User-Agent':'DS-Drawing-Compare-public-test'})
        with urllib.request.urlopen(request,timeout=30) as r:t=json.load(r)
        if t.get('truncated'):raise ValueError('Truncated public tree')
        out={}
        for i in t['tree']:
            p=Path(i['path'])
            if i['type']=='blob' and p.suffix.lower() in ('.dxf','.pdf') and 'manual' not in str(p).lower() and i.get('size',0)<10*1024**2:
                out.setdefault(p.name.casefold(),[]).append(i['path'])
        return out
    a0,b0=tree(old),tree(new)
    import re
    def normalized(mapping):
        result={}
        for key,paths in mapping.items():
            p=Path(key);stem=re.sub(r'_(?:v\d+(?:\.\d+)+|x\d+)\Z','',p.stem)
            result.setdefault(stem+p.suffix,[]).extend(paths)
        return result
    a,b=normalized(a0),normalized(b0);keys=[k for k in sorted(a.keys()&b.keys()) if len(a[k])==len(b[k])==1][:12]
    if not keys:append(repo,'release candidates','UNAVAILABLE',reason='No unique identical basenames between releases')
    for key in keys:
        try:
            p,u,ha=fetch(repo,old,a[key][0]);q,v,hb=fetch(repo,new,b[key][0])
            d=process({'op':'compare','docs':[{'path':str(x),'page':0} for x in (p,q)],'settings':{'dpi':100}},WORK/'cache')
            same=ha==hb;status=('PASS' if all(x['added']+x['removed']==0 for x in d['results']) else 'FAIL') if same else 'REVIEW'
            append(u,'public release pair',status,new_source=v,sha256=ha,new_sha256=hb,results=[{'name':x['name'],'added':x['added'],'removed':x['removed'],'method':x['method']} for x in d['results']],note=d['note'])
        except Exception as e:append(key,'public release pair','ERROR',error=str(e))
except Exception as e:append('VoronDesign/Voron-0','release candidates','UNAVAILABLE',reason=str(e))

summary={s:sum(r['status']==s for r in rows) for s in sorted({r['status'] for r in rows})}
(OUT/'public-test.json').write_text(json.dumps({'summary':summary,'method':'Pinned public drawings; controlled raster mutations; release basename candidates require human review. Full bridge tests compare original file to itself. No public source files included.','rows':rows},ensure_ascii=False,indent=2),encoding='utf-8')
with (OUT/'public-test.csv').open('w',encoding='utf-8-sig',newline='') as f:
    fields=sorted({k for r in rows for k in r});w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
    for r in rows:w.writerow({k:json.dumps(v,ensure_ascii=False) if isinstance(v,(dict,list)) else v for k,v in r.items()})
print('PUBLIC SUMMARY',json.dumps(summary),flush=True)
if summary.get('FAIL',0) or summary.get('ERROR',0) or not summary.get('PASS',0):raise RuntimeError('One or more controlled public drawing tests failed.')
