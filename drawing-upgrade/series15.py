"""Conservative scan and large-sheet helpers plus sequential revision report."""
from pathlib import Path
import math,json,csv,html,tempfile
import cv2,numpy as np
import engine as E

def tiled_differences(ia,ib,tol,tile=1024):
    """Threshold the same 5x5 distance transform using a sufficient halo.
    No approximation of masks or tolerance; no full float distance images.
    """
    if ia.shape!=ib.shape:raise ValueError('Niezgodne rozmiary masek')
    h,w=ia.shape;halo=int(math.ceil(tol))+4
    add=np.zeros((h,w),bool);rem=np.zeros((h,w),bool)
    for y in range(0,h,tile):
        for x in range(0,w,tile):
            v=min(h,y+tile);u=min(w,x+tile);y0=max(0,y-halo);x0=max(0,x-halo);y1=min(h,v+halo);x1=min(w,u+halo)
            a=ia[y0:y1,x0:x1];b=ib[y0:y1,x0:x1]
            dy=slice(y-y0,v-y0);dx=slice(x-x0,u-x0)
            da=cv2.distanceTransform(1-a,cv2.DIST_L2,5)
            add[y:v,x:u]=(b[dy,dx]>0)&(da[dy,dx]>tol)
            db=cv2.distanceTransform(1-b,cv2.DIST_L2,5)
            rem[y:v,x:u]=(a[dy,dx]>0)&(db[dy,dx]>tol)
    return add,rem

def near_two(mask):
    # DIST_L2 maskSize=3 has threshold <=2 for the diamond radius two.
    kernel=np.array([[0,0,1,0,0],[0,1,1,1,0],[1,1,1,1,1],[0,1,1,1,0],[0,0,1,0,0]],np.uint8)
    return cv2.dilate(mask,kernel)>0

def skew_angle(im):
    """Find a dominant small deviation from horizontal/vertical in line-rich scans."""
    f=min(1.,1800/max(im.shape));small=cv2.resize(im,None,fx=f,fy=f,interpolation=cv2.INTER_AREA) if f<1 else im
    ink=E.ink(small)*255
    lines=cv2.HoughLinesP(ink,1,np.pi/1800,threshold=70,minLineLength=max(50,int(min(small.shape)*.12)),maxLineGap=8)
    if lines is None:return None
    samples=[]
    for x,y,u,v in lines[:,0]:
        dx=u-x;dy=v-y;l=math.hypot(dx,dy)
        a=(math.degrees(math.atan2(dy,dx))+45)%90-45
        if abs(a)<=7:samples.append((a,l))
    if len(samples)<4:return None
    a,w=np.array(samples).T;order=np.argsort(a);a=a[order];w=w[order]
    angle=float(a[np.searchsorted(np.cumsum(w),w.sum()/2)])
    agree=float(w[np.abs(a-angle)<=.4].sum()/w.sum())
    if agree<.7:return None
    return angle,agree

def scan_result(a,b,tolerance,noise):
    aa,bb=skew_angle(a),skew_angle(b)
    if aa is None or bb is None:return None,'Prostowanie: brak wiarygodnego kierunku linii.'
    angle=bb[0]-aa[0]
    if abs(angle)<.15 or abs(angle)>5:return None,'Prostowanie: różnica kąta poza zakresem 0,15–5°.'
    rot=cv2.getRotationMatrix2D((b.shape[1]/2,b.shape[0]/2),angle,1.)
    # Estimate translation on rotated view, then compose into one interpolation.
    rotated=E.warp(b,rot,b.shape)
    M,q,method=E.align(a,rotated,local=False,allow_scale=False)
    if q<.55:return None,'Prostowanie: niska pewność wyrównania.'
    composed=(np.vstack([M,[0,0,1]])@np.vstack([rot,[0,0,1]]))[:2]
    base=E.compare(a,b,auto=True,tolerance=tolerance,min_pixels=noise)
    corrected=E.compare(a,b,name='Skan – prostowanie pomocnicze',auto=False,manual=composed,tolerance=tolerance,min_pixels=noise)
    if corrected.added+corrected.removed>=base.added+base.removed:
        return None,'Prostowanie: nie zmniejszyło różnic; zachowano oryginał.'
    corrected.method=f'Pomocnicze prostowanie {angle:+.3f}°; pełny wynik zachowano, nie zatwierdza zgodności.'
    return corrected,corrected.method

def revision_series(req,cache):
    import bridge
    from advanced import safe_cell
    from session10 import fingerprint
    paths=[Path(p).resolve() for p in req['paths']]
    if not 3<=len(paths)<=8 or len(set(paths))!=len(paths):raise ValueError('Wymagane 3–8 różnych plików w jawnej kolejności.')
    dest=Path(req['folder']).resolve()
    if not dest.is_dir():raise ValueError('Nieprawidłowy folder raportu.')
    hashes=[fingerprint(p) for p in paths]
    docs=[E.open_document(p) for p in paths]
    if any(len(d.pages)>20 for d in docs):raise ValueError('Limit 20 stron/układów na plik.')
    out=dest/'DS_historia_rewizji';n=1
    while out.exists():out=dest/f'DS_historia_rewizji_{n}';n+=1
    out.mkdir();rows=[]
    pairs=[(i,i+1) for i in range(len(paths)-1)]
    if req.get('baseline'):pairs.extend((0,i) for i in range(2,len(paths)))
    for i,j in pairs:
        record={'a':i+1,'b':j+1,'old':paths[i].name,'new':paths[j].name,'status':'Do sprawdzenia','pages':0,'note':''}
        if hashes[i]==hashes[j]:record['status']='Identyczny plik'
        elif len(docs[i].pages)!=len(docs[j].pages):record['note']='Różna liczba stron/układów – sprawdź ręcznie.'
        elif docs[i].kind==docs[j].kind=='cad' and docs[i].pages!=docs[j].pages:record['note']='Różne nazwy układów CAD.'
        else:
            changed=False;notes=[]
            try:
                for k in range(len(docs[i].pages)):
                    with tempfile.TemporaryDirectory(dir=cache) as td:
                        result=bridge.process({'op':'compare','docs':[{'path':str(paths[z]),'page':k,'fingerprint':hashes[z]} for z in (i,j)],'settings':{**req.get('settings',{}),'scale':False}},td)
                        changed|=any(r['added'] or r['removed'] for r in result['results']);record['pages']+=1
                        if result['note']:notes.append(result['note'])
                record['status']='Wykryto różnice' if changed else 'Nie wykryto różnic – sprawdź'
                record['note']=' '.join(notes)[:1500]
            except Exception as e:record['status']='Błąd – do sprawdzenia';record['note']=str(e)[:1500]
        rows.append(record)
    if hashes!=[fingerprint(p) for p in paths]:raise ValueError('Pliki źródłowe zmieniły się podczas analizy.')
    fields=list(rows[0])
    with (out/'rewizje.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f,delimiter=';');w.writerow(fields);w.writerows([[safe_cell(r[k]) for k in fields] for r in rows])
    from openpyxl import Workbook
    wb=Workbook();ws=wb.active;ws.title='Rewizje';ws.append(fields)
    for r in rows:ws.append([safe_cell(r[k]) for k in fields])
    ws.freeze_panes='A2';ws.auto_filter.ref=ws.dimensions
    for col,w in zip('ABCDEFG',(8,8,40,40,34,10,90)):ws.column_dimensions[col].width=w
    wb.save(out/'rewizje.xlsx')
    (out/'rewizje.json').write_text(json.dumps({'files':[{'name':p.name,'sha256':h} for p,h in zip(paths,hashes)],'rows':rows},ensure_ascii=False,indent=2),encoding='utf-8')
    esc=lambda t:html.escape(str(t))
    (out/'raport.html').write_text('<!doctype html><meta charset="utf-8"><h1>Historia rewizji</h1><p>Porównano strony w ich kolejności. Brak wykrytych różnic nie oznacza zatwierdzenia dokumentacji.</p><table border="1"><tr>'+''.join('<th>'+esc(k)+'</th>' for k in fields)+'</tr>'+''.join('<tr>'+''.join('<td>'+esc(r[k])+'</td>' for k in fields)+'</tr>' for r in rows)+'</table>',encoding='utf-8')
    return {'path':str(out),'rows':rows}


def bezier_points(a,b,c,d):
    """Adaptive flattening in pixel coordinates, maximum chord deviation bound 0.05 px."""
    out=[a]
    def visit(a,b,c,d,depth):
        e=d-a;length=float(np.linalg.norm(e))
        if length>1e-12:
            n=np.array([-e[1],e[0]])/length
            flat=max(abs((b-a)@n),abs((c-a)@n))
            projections=[(b-a)@e/(length**2),(c-a)@e/(length**2)]
            good=flat<=.05 and 0<=min(projections) and max(projections)<=1
        else:good=max(np.linalg.norm(b-a),np.linalg.norm(c-a))<=.05
        if good:out.append(d);return
        if depth>=15:raise ValueError('Limit dokładności aproksymacji krzywej PDF.')
        ab=(a+b)/2;bc=(b+c)/2;cd=(c+d)/2;abc=(ab+bc)/2;bcd=(bc+cd)/2;mid=(abc+bcd)/2
        visit(a,ab,abc,mid,depth+1);visit(mid,bcd,cd,d,depth+1)
    visit(a,b,c,d,0)
    return np.asarray(out)

def despeckle(im):
    """Optional removal of isolated 1–2 pixel ink components, not larger features."""
    mask=E.ink(im);n,labels,st,_=cv2.connectedComponentsWithStats(mask,8)
    tiny=st[:,4]<=2;tiny[0]=False
    remove=tiny[labels];out=im.copy();out[remove]=255
    return out,int(remove.sum())

def despeckle_result(a,b,tolerance,noise):
    aa,na=despeckle(a);bb,nb=despeckle(b)
    if not (na or nb):return None,'Oczyszczanie: brak izolowanych drobin.'
    r=E.compare(aa,bb,name='Skan – oczyszczanie pomocnicze',auto=True,tolerance=tolerance,min_pixels=noise)
    r.method+=f' • usunięto drobiny A/B {na}/{nb} px; możliwa utrata drobnych oznaczeń. Sprawdź pełny wynik.'
    return r,r.method
