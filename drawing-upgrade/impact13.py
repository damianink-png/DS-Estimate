"""Conservative technical classification and durable review identity."""
import re, json, hashlib, math
from pathlib import Path

RULES=[
 ('Gwinty','Obróbka skrawaniem',r'\bM\s*\d+(?:[.,]\d+)?(?:\s*[x×]\s*\d+(?:[.,]\d+)?)?(?:\s*[-–]\s*[45678][gGhH])?\b'),
 ('Gwinty','Obróbka skrawaniem',r'\b(?:G|R|Rp|Rc|NPT|UNC|UNF)\s*\d+\s*/\s*\d+\b'),
 ('Fazowanie','Obróbka skrawaniem',r'(?:\bC\s*\d+(?:[.,]\d+)?\b|\d+(?:[.,]\d+)?\s*[x×]\s*(?:30|45|60)\s*°)'),
 ('Chropowatość','Kontrola jakości',r'\bR(?:a|z|t|q)\s*=?\s*\d+(?:[.,]\d+)?'),
 ('Tolerancje','Kontrola jakości',r'[±]|(?:\b(?:H|h|G|g|F|f|JS|js)\d{1,2}\b)|[⏥⌖⟂∥◎⌭⌯⌓]'),
 ('Badania NDT','Kontrola jakości',r'\b(?:NDT|UT|MT|PT|RT|VT)\s*(?:\d+\s*%|EN\s+ISO\s+\d+)|\b(?:EN\s+ISO\s+)?(?:5817|17635|17640|3452|9934)\b'),
 ('Obróbka cieplna','Obróbka cieplna',r'\b(?:HRC|HBW|HV\d*|HARTOWAN\w*|HARDEN\w*|ODPUSZCZAN\w*|TEMPERED|ANNEAL\w*|NAWĘGLAN\w*)\b'),
 ('Powłoki','Malowanie / zabezpieczenia',r'\b(?:RAL\s*\d{4}|SA\s*2[.,]5|ISO\s*12944|OCYNK\w*|GALVANI[ZS]\w*|POWŁOK\w*|COATING\w*|DFT\s*\d+)'),
 ('Spoiny','Spawanie',r'(?:\b(?:SPOIN\w*|WELD\w*|SCHWEISS\w*)\b|^\s*[az]\s*\d+(?:[.,]\d+)?(?:\s+\d+(?:[.,]\d+)?)?\s*$)'),
 ('Materiał','Zakupy / przygotowanie',r'\b(?:S\d{3}(?:QL[12]?|J[02](?:\+N)?|JR|ML|MC)?|EN\s*AW[- ]?\d{4}|C45|42CrMo4|16MnCr5|1\.\d{4})\b'),
 ('Grubość / profil','Cięcie / gięcie',r'\b(?:RHS|SHS|CHS|HEA|HEB|IPE|UPN)\s*\d+|\b(?:t|thk|gr\.)\s*=?\s*\d+(?:[.,]\d+)?'),
 ('Głębokość','Obróbka skrawaniem',r'\b(?:DEPTH|GŁĘBOKOŚĆ|TIEFE)\s*[:=]?\s*\d+'),
 ('Normy','Kontrola jakości',r'\b(?:EN\s+ISO|PN[- ]EN|ISO|DIN|ASTM)\s*[- ]?\d{3,}'),
 ('Średnice / promienie','Obróbka skrawaniem',r'[Ø⌀]\s*\d+|\bR\s*\d+(?:[.,]\d+)?\b'),
 ('Dokumentacja','Dokumentacja',r'\b(?:REVISION|REWIZJA|DRAWING\s+NO|NR\s+RYSUNKU|INDEX)\b'),
]
def classify(change):
    # Labels in paired text only. Multiple plausible processes stay visible.
    a,b=change.get('old',''),change.get('new','')
    a=str(a or '').strip();b=str(b or '').strip()
    if not (a or b):return {'categories':[],'processes':[],'priority':'Do oceny','basis':'Geometria – bez przypisanego procesu'}
    hits=[(label,process) for label,process,pattern in RULES if any(re.search(pattern,t,re.I) for t in (a,b))]
    categories=list(dict.fromkeys(x[0] for x in hits));processes=list(dict.fromkeys(x[1] for x in hits))
    if not hits:return {'categories':[],'processes':[],'priority':'Do oceny','basis':'Nierozpoznany opis'}
    return {'categories':categories,'processes':processes,'priority':'Do weryfikacji technicznej' if any(x!='Dokumentacja' for x in processes) else 'Możliwa dokumentacyjna','basis':'Heurystyka opisu – nie decyzja produkcyjna'}

def result_identity(data):
    # Ordered exact results, source hashes and settings. Ignore display timings.
    meta=data['meta']
    key={'fingerprints':meta.get('fingerprints',[]),'docs':[{'page':d.get('page',0)} for d in meta['docs']],
         'settings':meta['settings'],'pairs':meta['pairs'],'ignores':meta['ignores'],'anchors':meta.get('anchors',[]),
         'results':[{k:r[k] for k in ('name','unit','width','height','changes')} for r in data['results']]}
    if meta.get('scaledViews'):
        key['scaledViews']=meta['scaledViews']
    if meta.get('viewPoints'):
        key['viewPoints']={i:pts for i,pts in enumerate(meta['viewPoints']) if pts is not None}
    return hashlib.sha256(json.dumps(key,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()).hexdigest()

def validate_review(data,review):
    if not isinstance(review,dict) or review.get('identity')!=result_identity(data):
        return {'reviewed':{},'comments':{},'restored':False}
    valid={f'{i}:{j}' for i,r in enumerate(data['results']) for j in range(len(r['changes']))}
    r=review.get('reviewed',{});c=review.get('comments',{})
    if not isinstance(r,dict) or not isinstance(c,dict):return {'reviewed':{},'comments':{},'restored':False}
    return {'reviewed':{k:v for k,v in r.items() if k in valid and (v is True or v=='irrelevant')},
            'comments':{k:v[:1000] for k,v in c.items() if k in valid and isinstance(v,str)},'restored':True}

def impact_report(out,data):
    import csv
    from advanced import safe_cell
    with (out/'wplyw_na_produkcje.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f,delimiter=';')
        w.writerow(['Wynik','Nr','Stary opis','Nowy opis','Kategorie','Możliwe procesy','Priorytet pomocniczy','Podstawa'])
        for r in data['results']:
            for j,c in enumerate(r['changes']):
                z=c.get('impact') or classify(c)
                w.writerow([safe_cell(r['name']),j+1,safe_cell(c.get('old','')),safe_cell(c.get('new','')),safe_cell(', '.join(z['categories'])),safe_cell(', '.join(z['processes'])),safe_cell(z['priority']),safe_cell(z['basis'])])


def refine_integer_shift(a,b,M,quality):
    """Refine a near pure translation on complete full-resolution grayscale content.
    Integer candidates use exact overlap and account for all pixels outside overlap.
    Never change scale or rotation; leave identity decisions alone.
    """
    import cv2,numpy as np
    if quality<.35 or not np.isfinite(M).all() or not np.allclose(M[:,:2],np.eye(2),atol=1e-8,rtol=0):return M,False
    delta=M[:,2];center=np.rint(delta).astype(int)
    if np.max(np.abs(delta))<.75:return M,False
    if max(a.size,b.size)>12_000_000:return M,False
    A=255-a;B=255-b;ha,wa=A.shape;hb,wb=B.shape
    total=float(cv2.sumElems(A)[0]+cv2.sumElems(B)[0])
    def integer_loss(dx,dy):
        x=max(0,dx);y=max(0,dy);u=min(wa,wb+dx);v=min(ha,hb+dy)
        if u<=x or v<=y:return total
        aa=A[y:v,x:u];bb=B[y-dy:v-dy,x-dx:u-dx]
        return total-cv2.sumElems(aa)[0]-cv2.sumElems(bb)[0]+cv2.norm(aa,bb,cv2.NORM_L1)
    # Search around the downsampled estimate, not just its rounded value.
    candidates=[(integer_loss(int(center[0]+x),int(center[1]+y)),x*x+y*y,int(center[0]+x),int(center[1]+y)) for y in range(-2,3) for x in range(-2,3)]
    new,_,dx,dy=min(candidates)
    if np.array_equal(delta,[dx,dy]):return M,False
    if np.array_equal(delta,np.rint(delta)):
        old=integer_loss(*map(int,delta))
    else:
        lo=np.minimum([0,0],np.floor(delta)).astype(int)-1
        hi=np.maximum([wa,ha],np.ceil(delta).astype(int)+[wb,hb])+1
        w,h=map(int,hi-lo)
        if w*h>14_000_000:return M,False
        canvas=np.zeros((h,w),np.uint8);x,y=map(int,-lo);canvas[y:y+ha,x:x+wa]=A
        t=np.array([[1.,0.,delta[0]-lo[0]],[0.,1.,delta[1]-lo[1]]])
        warped=cv2.warpAffine(B,t,(w,h),flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_CONSTANT,borderValue=0)
        old=cv2.norm(canvas,warped,cv2.NORM_L1)
    # Use a strict improvement, even when a small residual is hidden by a real edit.
    if new+max(1.,total*.00001)<old:
        result=M.copy();result[:,2]=[dx,dy]
        return result,True
    return M,False
