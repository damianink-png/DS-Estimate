from pathlib import Path
import json
def replace(path,old,new):
    p=Path(path);s=p.read_text(encoding='utf-8')
    if s.count(old)!=1:raise RuntimeError(f'{path}: expected one occurrence: {old[:120]}')
    p.write_text(s.replace(old,new),encoding='utf-8')

replace('vector_engine.py','def extract(path,index,shape):','def extract(path,index,shape,nominal=None,adaptive=False):')
replace('vector_engine.py','sx=shape[1]/pg.rect.width; sy=shape[0]/pg.rect.height','sx=shape[1]/pg.rect.width if nominal is None else nominal; sy=shape[0]/pg.rect.height if nominal is None else nominal')
replace('vector_engine.py',"a,b,c,e=[pt(v) for v in it[1:5]]; t=np.linspace(0,1,16)[:,None]; pts=(1-t)**3*a+3*(1-t)**2*t*b+3*(1-t)*t*t*c+t**3*e;kind='c'","""a,b,c,e=[pt(v) for v in it[1:5]]
                    if adaptive:
                        from series15 import bezier_points
                        pts=bezier_points(a,b,c,e)
                    else:
                        t=np.linspace(0,1,16)[:,None];pts=(1-t)**3*a+3*(1-t)**2*t*b+3*(1-t)*t*t*c+t**3*e
                    kind='c'""")
replace('engine.py','    ia=ink(A0); da=cv2.distanceTransform(1-ia,cv2.DIST_L2,3)','    from series15 import near_two\n    ia=ink(A0); da=near_two(ia);na=int(ia.sum());orig_ink=int(ink(B).sum())')
replace('engine.py','n=int(wb.sum()); na=int(ia.sum()); orig=int(ink(B).sum())*abs(np.linalg.det(m[:,:2]));','n=int(wb.sum()); orig=orig_ink*abs(np.linalg.det(m[:,:2]));')
replace('engine.py','db=cv2.distanceTransform(1-wb,cv2.DIST_L2,3); p=float((da[wb>0]<=2).mean()); r=float((db[ia>0]<=2).mean());','db=near_two(wb); p=float(da[wb>0].mean()); r=float(db[ia>0].mean());')
replace('engine.py','    else:\n        da=cv2.distanceTransform(1-ia,cv2.DIST_L2,5);db=cv2.distanceTransform(1-ib,cv2.DIST_L2,5)','    elif ia.size>4_000_000:\n        from series15 import tiled_differences\n        add,rem=tiled_differences(ia,ib,tolerance)\n    else:\n        da=cv2.distanceTransform(1-ia,cv2.DIST_L2,5);db=cv2.distanceTransform(1-ib,cv2.DIST_L2,5)')
replace('bridge.py','import mixed14 as M14','import mixed14 as M14\nimport series15 as S15')
replace('bridge.py',"'version':'0.14.0'","'version':'0.15.0'")
replace('test_bridge.py',"['version']=='0.14.0'","['version']=='0.15.0'")
replace('bridge.py',"scanHatch=bool(s.get('scanHatch',False)))","scanHatch=bool(s.get('scanHatch',False)),deskew=bool(s.get('deskew',False)))")
replace('bridge.py',"    if op=='batch':return ADV.batch(req,cache)","    if op=='batch':return ADV.batch(req,cache)\n    if op=='revision_series':return S15.revision_series(req,cache)")
replace('bridge.py',"mr,note=M14.mixed_compare(docs,[int(d.get('page',0)) for d in specs],imgs,raster[0],s['dpi'],s['vectorTolerance']);res.append(mr)","""mr,note=M14.mixed_compare(docs,[int(d.get('page',0)) for d in specs],imgs,raster[0],s['dpi'],s['vectorTolerance']);res.append(mr)
                try:
                    cr,cnote=M14.mixed_compare(docs,[int(d.get('page',0)) for d in specs],imgs,raster[0],s['dpi'],s['vectorTolerance'],curves=True);res.append(cr);note+=' '+cnote
                except Exception as e:note+=' Krzywe nieporównane: '+str(e)""")
replace('bridge.py',"    layers=S10.layer_specs(res,raster,pairs)","""    if s['deskew']:
        if pairs or any(ignores) or max(max(im.shape) for im in imgs)>4000:note+=' Prostowanie pominięto: pary/maski lub limit 4000 px.'
        elif any(d.kind=='image' for d in docs):
            try:
                dr,dnote=S15.scan_result(a,b,s['tolerance'],s['noise'])
                if dr is not None:res.append(dr)
                note+=' '+dnote
            except Exception as e:note+=' Prostowanie niedostępne: '+str(e)
        else:note+=' Prostowanie pomocnicze dostępne dla obrazów skanów (PNG/JPG/TIFF).'
    layers=S10.layer_specs(res,raster,pairs)""")
replace('session10.py',"'Odcinki PDF/CAD – '):","'Odcinki PDF/CAD – ','Ścieżki PDF/CAD – '):")
replace('src/App.svelte','scanHatch:false','scanHatch:false,deskew:false')
replace('src/App.svelte',"  async function runBatch(){","""  let revisionFiles=$state([]),seriesRows=$state([]),seriesPath=$state(''),compareBaseline=$state(false);
  async function addRevision(){if(busy||revisionFiles.length>=8)return;try{const p=await open({multiple:false,filters:[{name:'Rysunki',extensions:['pdf','dxf','dwg','png','jpg','jpeg','tif','tiff','bmp','webp']}]});if(p&&!revisionFiles.includes(p)){revisionFiles=[...revisionFiles,p];seriesRows=[];seriesPath='';}}catch(e){error=String(e);}}
  function moveRevision(i,d){const j=i+d;if(j<0||j>=revisionFiles.length)return;const next=[...revisionFiles];[next[i],next[j]]=[next[j],next[i]];revisionFiles=next;seriesRows=[];seriesPath='';}
  async function runSeries(){try{const folder=await open({directory:true,multiple:false});if(folder)await task('Porównywanie historii rewizji…',async()=>{seriesRows=[];seriesPath='';const d=await call('revision_series',{paths:$state.snapshot(revisionFiles),folder,baseline:compareBaseline,settings:$state.snapshot(settings)});seriesRows=d.rows;seriesPath=d.path;status='Zapisano historię: '+d.path;});}catch(e){error=String(e);}}
  async function runBatch(){""")
replace('src/App.svelte','<button class="primary" disabled={busy||!batchFolders.every(Boolean)} onclick={runBatch}>Porównaj foldery i zapisz raport</button>','''<button class="primary" disabled={busy||!batchFolders.every(Boolean)} onclick={runBatch}>Porównaj foldery i zapisz raport</button>
    <div class="setting"><div><b>Historia rewizji</b><small>Dodaj 3–8 rysunków od najstarszego do najnowszego. Kolejne pary, opcjonalnie względem pierwszej. Strony według kolejności.</small></div><button disabled={busy||revisionFiles.length>=8} onclick={addRevision}>+ Rewizja</button></div>
    {#each revisionFiles as p,i}<div class="setting"><div><b>{i+1}. {p.split(/[\\\\/]/).pop()}</b><small>{p}</small></div><div><button disabled={busy||i===0} onclick={()=>moveRevision(i,-1)}>↑</button><button disabled={busy||i===revisionFiles.length-1} onclick={()=>moveRevision(i,1)}>↓</button><button disabled={busy} onclick={()=>{revisionFiles=revisionFiles.filter((_,j)=>j!==i);seriesRows=[];seriesPath='';}}>Usuń</button></div></div>{/each}
    <label class="toggle"><input type="checkbox" bind:checked={compareBaseline}/> Porównaj także z pierwszą rewizją</label>
    <button class="primary" disabled={busy||revisionFiles.length<3} onclick={runSeries}>Porównaj historię i zapisz raport</button>
    {#if seriesPath}<p>{seriesPath}</p>{#each seriesRows as r}<div class="setting"><div><b>{r.a} → {r.b}: {r.old} → {r.new}</b><small>{r.note}</small></div><span>{r.status}</span></div>{/each}{/if}''')
replace('src/App.svelte',"['scanHatch','Pomocniczy filtr kreskowania skanu','Osobny wynik gęstych obszarów. Może ukryć rzeczywistą zmianę; zawsze sprawdź pełny wynik.']","['scanHatch','Pomocniczy filtr kreskowania skanu','Osobny wynik gęstych obszarów. Może ukryć rzeczywistą zmianę; zawsze sprawdź pełny wynik.'],['deskew','Pomocnicze prostowanie skanu','Dodatkowy wynik dla obrazów przy dominującym kącie 0,15–5°. Nie zastępuje pełnego wyniku.']")
replace('src/App.svelte','<span class="version">0.14 beta</span>','<span class="version">0.15 beta</span>')
for path in ('package.json','src-tauri/tauri.conf.json'):
    p=Path(path);d=json.loads(p.read_text(encoding='utf-8'));d['version']='0.15.0';p.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
replace('src-tauri/Cargo.toml','version = "0.14.0"','version = "0.15.0"')
p=Path('README.md');s=p.read_text(encoding='utf-8').replace('0.14 beta','0.15 beta',1)
p.write_text(s+"""
## 0.15 beta
- Nominalne współrzędne wektorów PDF/CAD, bez deformacji od zaokrąglenia bitmapy. Dodatkowy wynik pokrycia ścieżek z aproksymowanymi krzywymi; nie interpretuje promieni, stylów, tekstów, wypełnień, krotności. Pełny raster zachowano.
- Historia 3–8 jawnie uporządkowanych rewizji, kolejne pary i opcjonalnie względem pierwszej, strony według kolejności; CSV/XLSX/JSON/HTML.
- Pomocnicze prostowanie obrazów skanów (PNG/JPG/TIFF), dominujące linie, kąt względny 0,15–5°, brak automatycznego zatwierdzania; pełny wynik zachowano.
- Porównanie masek dużych arkuszy z tolerancją >1 px w kafelkach z halo, bez dwóch pełnych map float. Równoważna morfologia do oceny dopasowania w tolerancji 2 px. Nadal potrzebne pełne obrazy i mapy grupowania zmian; nie jest to pełne renderowanie kafelkowe ani GPU.
""",encoding='utf-8')

replace('bridge.py',"deskew=bool(s.get('deskew',False)))","deskew=bool(s.get('deskew',False)),despeckle=bool(s.get('despeckle',False)))")
replace('bridge.py',"    layers=S10.layer_specs(res,raster,pairs)","""    if s['despeckle']:
        if pairs or any(ignores) or max(max(im.shape) for im in imgs)>4000:note+=' Oczyszczanie pominięto: pary/maski lub limit 4000 px.'
        elif any(d.kind=='image' for d in docs):
            try:
                dr,dnote=S15.despeckle_result(a,b,s['tolerance'],s['noise'])
                if dr is not None:res.append(dr)
                note+=' '+dnote
            except Exception as e:note+=' Oczyszczanie niedostępne: '+str(e)
        else:note+=' Oczyszczanie pomocnicze dostępne dla obrazów skanów.'
    layers=S10.layer_specs(res,raster,pairs)""")
replace('src/App.svelte','deskew:false','deskew:false,despeckle:false')
replace('src/App.svelte',"['deskew','Pomocnicze prostowanie skanu','Dodatkowy wynik dla obrazów przy dominującym kącie 0,15–5°. Nie zastępuje pełnego wyniku.']","['deskew','Pomocnicze prostowanie skanu','Dodatkowy wynik dla obrazów przy dominującym kącie 0,15–5°. Nie zastępuje pełnego wyniku.'],['despeckle','Pomocnicze oczyszczanie skanu','Usuwa izolowane komponenty 1–2 px tylko w dodatkowym wyniku. Może ukryć drobne oznaczenia.']")
