"""Apply the 0.8 pilot changes to the extracted 0.4 source. Run from source root."""
from pathlib import Path
import json

def replace(path,old,new):
    p=Path(path);s=p.read_text(encoding='utf-8')
    if s.count(old)!=1:raise RuntimeError(f'{path}: expected exactly one matching source fragment: {old[:90]}')
    p.write_text(s.replace(old,new),encoding='utf-8')

replace('engine.py',"        candidates.append(('środki obrysów',shift(x+w/2-X-W/2,y+h/2-Y-H/2)))", """        candidates.append(('środki obrysów',shift(x+w/2-X-W/2,y+h/2-Y-H/2)))
        for angle in (90,180,270):
            # Rigid quarter turns: no affine deformation, no scaling unless separately allowed.
            R=cv2.getRotationMatrix2D((X+W/2,Y+H/2),angle,1.)
            R[:,2]+=np.array([x+w/2-X-W/2,y+h/2-Y-H/2])
            candidates.append((f'obrót {angle}°',R))""")
replace('engine.py',"    exe=shutil.which('dwg2dxf') or next((str(p) for p in (root/'dwg2dxf.exe',root/'tools'/'dwg2dxf.exe') if p.exists()),None)", """    bundled=root/'tools'/'libredwg'
    candidates=[root/'dwg2dxf.exe',root/'tools'/'dwg2dxf.exe']
    if bundled.is_dir():candidates.extend(sorted(bundled.rglob('dwg2dxf.exe')))
    exe=next((str(p) for p in candidates if p.is_file()),None) or shutil.which('dwg2dxf')""")
replace('engine.py',"capture_output=True,timeout=120)","capture_output=True,timeout=120,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))")
replace('engine.py',"def auto_find(a_crop,b):","def auto_find(a_crop,b,allow_scale=False):")
replace('engine.py',"    for f in (.65,.8,.9,1.,1.1,1.25,1.5):","    for f in ((.65,.8,.9,1.,1.1,1.25,1.5) if allow_scale else (1.,)):")
replace('engine.py',"mask_b=(),allow_scale=False):","mask_b=(),allow_scale=False,manual=None):")
replace('engine.py',"    if auto:\n        aa=a.copy(); bb=b.copy()","    if manual is not None: M=manual.copy(); q=-1.; method='wyrównanie ręczne'\n    elif auto:\n        aa=a.copy(); bb=b.copy()")
replace('engine.py',"    # Expand output canvas to include both sheets, even transformed margins.","    if abs(np.linalg.norm(M[:,0])-1.)>.001: method+=f' • skala {np.linalg.norm(M[:,0]):.5f} (sprawdź wymiar!)'\n    # Expand output canvas to include both sheets, even transformed margins.")

replace('views.py',"def _similar(a,b,allow_scale=False):","def _similar_one(a,b,allow_scale=False):")
replace('views.py',"def propose(a,b,exclude_a=(),exclude_b=(),allow_scale=False):", """def _similar(a,b,allow_scale=False):
    B,w,h=b
    return max(_similar_one(a,(np.rot90(B,k),h if k%2 else w,w if k%2 else h),allow_scale) for k in range(4))

def propose(a,b,exclude_a=(),exclude_b=(),allow_scale=False):""")

replace('bridge.py',"import vector_engine as VE","import vector_engine as VE\nimport advanced as ADV\nVE.category=ADV.category")
replace('bridge.py',"vector=bool(s.get('vector',True)))","vector=bool(s.get('vector',True)),ocr=bool(s.get('ocr',False)),ocrLang=str(s.get('ocrLang','pol+eng+deu+fra')))")
replace('bridge.py',"    if op=='ping':return {'version':'0.4.0'}","    if op=='ping':return {'version':'0.8.0'}\n    if op=='batch':return ADV.batch(req,cache)")
replace('bridge.py',"r,q,second=E.auto_find(a[y:v,x:u],b);","r,q,second=E.auto_find(a[y:v,x:u],b,s['scale']);")
replace('bridge.py',"    res=[E.compare(a,b,", """    manual=None
    if req.get('anchors'):
        anchors=req['anchors']
        if len(anchors)!=2 or len(anchors[0]) not in (2,3) or len(anchors[1])!=len(anchors[0]):
            raise ValueError('Wskaż po dwa lub trzy odpowiadające punkty na obu rysunkach.')
        for pp,im in zip(anchors,imgs):
            if any(len(p)!=2 or not (0<=p[0]<im.shape[1] and 0<=p[1]<im.shape[0]) for p in pp):
                raise ValueError('Punkty poza rysunkiem.')
        manual=ADV.manual_transform(*anchors,s['scale'])
    res=[E.compare(a,b,""")
replace('bridge.py',"mask_b=ignores[1]+[p[1] for p in pairs],**common)]","mask_b=ignores[1]+[p[1] for p in pairs],manual=manual,**common)]")
replace('bridge.py',"    note=''\n    if s['vector']","    raster=list(res);note=''\n    if s['vector']")
replace('bridge.py',"    elif s['vector']:note='Tryb wektorowy dostępny dla pary PDF; użyto rastra.'","""    elif s['vector'] and all(d.kind=='cad' for d in docs):
        try:
            vr,note=ADV.cad_compare(docs,[int(d.get('page',0)) for d in specs],s['vectorTolerance']);res.append(vr)
            if pairs or any(ignores) or manual is not None:note+='; CAD WCS obejmuje pełny układ bez masek i lokalnych transformacji.'
        except Exception as e:note='Nie wykonano porównania CAD: '+str(e)
    elif s['vector']:note='Tryb wektorowy wymaga dwóch PDF albo dwóch CAD; użyto rastra.'
    if s['ocr']:
        try:
            rr,ocr_note=ADV.ocr_compare(imgs,raster,pairs,ignores,s['ocrLang']);res.extend(rr);note+=' '+ocr_note
        except Exception as e:note+=' OCR niedostępny: '+str(e)""")
replace('bridge.py',"settings=s,pairs=pairs,ignores=ignores,note=note","settings=s,pairs=pairs,ignores=ignores,anchors=req.get('anchors',[]),note=note")
replace('bridge.py',"w.writerows(rows)","w.writerows([[ADV.safe_cell(x) if isinstance(x,str) else x for x in row] for row in rows])")
replace('test_bridge.py',"['version']=='0.4.0'","['version']=='0.8.0'")

# Explicitly label, but never suppress, uniquely translated geometry.
replace('vector_engine.py',"    for i,a in enumerate(A):\n        if i in pairs:", """    moved={}; moved_used=set()
    # Restrict work and require reciprocal uniqueness; repeated parts stay added/removed.
    ga={};gb={}
    def sig(obj):
        p=obj['pts'];d=np.ptp(p,axis=0)
        return (obj['kind'],len(p),round(float(d[0])/max(tol,0.01)),round(float(d[1])/max(tol,0.01)),obj['style'])
    for i,obj in enumerate(A):
        if obj['kind'] in ('l','c'):ga.setdefault(sig(obj),[]).append(i)
    for j,obj in enumerate(B):
        if obj['kind'] in ('l','c'):gb.setdefault(sig(obj),[]).append(j)
    for key,ii in ga.items():
        jj=gb.get(key,[])
        if len(ii)!=1 or len(jj)!=1:continue
        i,j=ii[0],jj[0];a,b=A[i],B[j]
        p,q=a['pts'],b['pts'];delta=q.mean(0)-p.mean(0)
        if np.linalg.norm(delta)>max(3.,tol*5) and _same(dict(a,pts=p-p.mean(0)),dict(b,pts=q-q.mean(0)),tol):
            moved[i]=j;moved_used.add(j)
    for i,a in enumerate(A):
        if i in moved:
            record(a,B[moved[i]],'Możliwe przesunięcie obiektu – sprawdź')
        elif i in pairs:""")
replace('vector_engine.py',"if j not in used:record(None,b,","if j not in used and j not in moved_used:record(None,b,")
# CAD uses the same matcher; don't mislabel method as PDF.
replace('vector_engine.py',"f'Wektor PDF • wspólne: {len(both)} • {notes}'","f'Wektor / tekst • wspólne: {len(both)} • {notes}'")

replace('src/Drawing.svelte',"onzoom=null } = $props();","onzoom=null, onpoint=null, points=[] } = $props();")
replace('src/Drawing.svelte',"function down(e){if(!image)return; if(e.button===0","function down(e){if(!image)return; if(e.button===0&&onpoint&&!e.shiftKey){const p=point(e,false).map(Math.round);if(p[0]>=0&&p[0]<W&&p[1]>=0&&p[1]<H)onpoint(p);e.preventDefault();return;} if(e.button===0")
replace('src/Drawing.svelte',"      {#each marks as mark}","""      {#each points as p,i}
        <circle cx={p[0]} cy={p[1]} r={Math.max(3,W/180/zoom)} fill="#0daee8" stroke="white" vector-effect="non-scaling-stroke"/>
        <text x={p[0]+5} y={p[1]-5} font-size={Math.max(9,W/90/zoom)} fill="#0daee8">{i+1}</text>
      {/each}
      {#each marks as mark}""")
replace('src/App.svelte',"scale:false,vector:true","scale:false,vector:true,ocr:false,ocrLang:'pol+eng+deu+fra',autoViews:true")
replace('src/App.svelte',"  let sync=$state(false)","  let anchors=$state([[],[]]), pointMode=$state(false), pointCount=$state(3), batchFolders=$state([null,null]), batchRows=$state([]), batchPath=$state('');\n  let sync=$state(false)")
replace('src/App.svelte',"ignores:$state.snapshot(ignores)});","ignores:$state.snapshot(ignores),anchors:anchorsReady()?$state.snapshot(anchors):[]});")
replace('src/App.svelte',"function clearAreas(){pairs=[];","function clearAreas(){anchors=[[],[]];pointMode=false;pairs=[];")
replace('src/App.svelte',"  async function run(){","""  function anchorsReady(){return anchors[0].length>=2&&anchors.every(p=>p.length===(pointMode?pointCount:anchors[0].length));}
  function startPoints(count){
    anchors=[[],[]];pointCount=count;pointMode=true;proposals=[];invalidate();error='';
    status=`Wskaż ${count} odpowiadające punkty na A i B w tej samej kolejności.`;
  }
  function setPoint(i,p){
    if(busy||!pointMode||anchors[i].length>=pointCount)return;
    anchors[i]=[...anchors[i],p];invalidate();error='';
    if(anchorsReady()){
      pointMode=false;status=`Zapisano ${pointCount} pary punktów. Porównaj rewizje.`;
    }else{
      status=`Punkty A: ${anchors[0].length}/${pointCount} · B: ${anchors[1].length}/${pointCount}`;
    }
  }
  function undoPoint(i){
    if(!pointMode)pointCount=anchors[0].length;
    anchors[i]=anchors[i].slice(0,-1);pointMode=true;invalidate();error='';
    status=`Wskaż ponownie punkt ${anchors[i].length+1} na rysunku ${i?'B':'A'}.`;
  }
  async function chooseFolder(i){if(busy)return;try{const p=await open({directory:true,multiple:false});if(p){batchFolders[i]=p;batchRows=[];batchPath='';}}catch(e){error=String(e);}}
  async function runBatch(){if(busy||!batchFolders.every(Boolean))return;try{const folder=await open({directory:true,multiple:false});if(folder)await task('Porównywanie kompletów dokumentacji…',async()=>{batchRows=[];batchPath='';const d=await call('batch',{folders:$state.snapshot(batchFolders),folder,settings:$state.snapshot(settings)});batchRows=d.rows;batchPath=d.path;status='Zapisano zestawienie: '+d.path;});}catch(e){error=String(e);}}
  async function run(){if(pointMode||anchors.some(p=>p.length)&&!anchorsReady()){error='Dokończ lub usuń punkty wyrównania.';return;}""")
replace('src/App.svelte',"invalidate();const d=await call('compare',spec());","""invalidate();if(settings.autoViews&&!pairs.length&&!anchors[0].length&&!ignores.some(p=>p.length)){const v=await call('detect',spec());if(v.proposals.length){proposals=v.proposals;status='Sprawdź wykryte pary, zatwierdź i ponownie kliknij Porównaj.';return;}}const d=await call('compare',spec());""")
# Rejection must allow continuing without repeated auto-detection.
replace('src/App.svelte',"onclick={()=>proposals=[]}>Odrzuć","onclick={()=>{proposals=[];settings.autoViews=false;}}>Odrzuć")
replace('src/App.svelte','<span class="version">0.4</span>','<span class="version">0.8 beta</span>')
replace('src/App.svelte',"['Porównanie','Wyniki','Ustawienia']","['Porównanie','Wyniki','Foldery','Ustawienia']")
replace('src/App.svelte','      <button class="action subtle" disabled={busy} onclick={clearAreas}>','''      <div class="session-buttons">
        <button disabled={!ready||busy} onclick={()=>startPoints(2)}>Wyrównaj 2 punktami</button>
        <button disabled={!ready||busy} onclick={()=>startPoints(3)}>Wyrównaj 3 punktami</button>
      </div>
      {#if pointMode||anchors.some(p=>p.length)}
        <div class="area-info"><span>A {anchors[0].length}/{pointMode?pointCount:anchors[0].length} · B {anchors[1].length}/{pointMode?pointCount:anchors[0].length}</span>
          <button disabled={busy} onclick={()=>{anchors=[[],[]];pointMode=false;invalidate();error='';status='Usunięto punkty wyrównania.';}}>Usuń punkty</button>
        </div>
        <div class="session-buttons">
          <button disabled={busy||!anchors[0].length} onclick={()=>undoPoint(0)}>Cofnij punkt A</button>
          <button disabled={busy||!anchors[1].length} onclick={()=>undoPoint(1)}>Cofnij punkt B</button>
        </div>
      {/if}
      <button class="action subtle" disabled={busy} onclick={clearAreas}>''')
replace('src/App.svelte','onselect={r=>setSelect(i,r)} focus=','onselect={r=>setSelect(i,r)} onpoint={pointMode?p=>setPoint(i,p):null} points={anchors[i]} focus=')
replace('src/App.svelte','  {:else}\n  <main class="settings-page">','''  {:else if tab==='Foldery'}
  <main class="settings-page"><section class="panel settings-panel"><h1>Porównywanie kompletów dokumentacji</h1><p>Do 200 rysunków na folder, 20 stron na dokument. Niepewne pary pozostają do sprawdzenia.</p>
    {#each batchFolders as folder,i}<div class="setting"><div><b>{i?'Nowa dokumentacja':'Stara dokumentacja'}</b><small>{folder||'Nie wybrano folderu'}</small></div><button disabled={busy} onclick={()=>chooseFolder(i)}>Wybierz folder</button></div>{/each}
    <button class="primary" disabled={busy||!batchFolders.every(Boolean)} onclick={runBatch}>Porównaj foldery i zapisz raport</button>
    {#if batchPath}<p>{batchPath}</p><p>Raport CSV, XLSX, HTML i PDF · {batchRows.length} pozycji.</p><div style="max-height:420px;overflow:auto">{#each batchRows as r}<div class="setting"><div><b>{r.key}</b><small>{r.old} → {r.new}</small><small>{r.note}</small></div><span>{r.status}</span></div>{/each}</div>{/if}
  </section></main>
  {:else}
  <main class="settings-page">''')
replace('src/App.svelte',"['vector','Porównuj wektory PDF','Osobny wynik analizy geometrii i tekstu.']","['vector','Porównuj wektory PDF / CAD','Osobny wynik geometrii i tekstu. CAD w układzie WCS.'],['autoViews','Proponuj rzuty automatycznie','Zatwierdzenie par przed analizą.'],['ocr','OCR offline','Dodatkowa analiza tekstu ze skanów. Wymaga Tesseract.']")
replace('src/App.svelte','<p class="hint">DWG wymaga lokalnego konwertera. OCR nie jest jeszcze dostępny.</p>','''<div class="setting"><div><b>Język OCR</b><small>Odczyt wymaga weryfikacji, zwłaszcza symboli technicznych.</small></div><select disabled={busy} value={settings.ocrLang} onchange={e=>changeSetting('ocrLang',e.currentTarget.value)}>{#each [['pol+eng+deu+fra','PL + EN + DE + FR'],['pol','Polski'],['eng','Angielski'],['deu','Niemiecki'],['fra','Francuski']] as lang}<option value={lang[0]}>{lang[1]}</option>{/each}</select></div><p class="hint">DWG: lokalny konwerter LibreDWG / ODA. Wektor CAD nie uwzględnia lokalnego wyrównania ani masek. OCR nie potwierdza zgodności oznaczeń.</p>''')
for path in ('package.json','src-tauri/tauri.conf.json','tsconfig.json'):
    p=Path(path);d=json.loads(p.read_text(encoding='utf-8'))
    if path=='tsconfig.json':d['compilerOptions']['noEmit']=True
    else:d['version']='0.8.0'
    p.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
replace('src-tauri/Cargo.toml','version = "0.4.0"','version = "0.8.0"')
Path('svelte.config.js').write_text("import { vitePreprocess } from '@sveltejs/vite-plugin-svelte';\nexport default { preprocess: vitePreprocess() };\n",encoding='utf-8')
with Path('requirements.txt').open('a',encoding='utf-8') as f:f.write('\nopenpyxl>=3.1,<4\n')
p=Path('README.md');p.write_text("""# DS Drawing Compare 0.8 beta
Svelte 5 / Tauri 2 / Python, AGPL-3.0. Zachowano informacje o ZGmax w README-0.3.md.
Uruchom DS-Drawing-Compare.exe obok ds-engine.exe; wymagany WebView2. DWG używa lokalnego LibreDWG (jeżeli dołączony do paczki) lub ODA; nie wszystkie obiekty DWG są obsługiwane. OCR korzysta z lokalnego Tesseract w folderze ocr lub na PATH; języki PL/EN/DE/FR.
0.5: propozycje rzutów uwzględniają obroty 90/180/270 stopni, 3 punkty ręczne, domyślnie bez skali, niepewne pary odrzucone.
0.6: dodatkowy wektor CAD w WCS, wspólne jednostki i skala; nie obsługuje wszystkich obiektów CAD; nieplanarność i pominięcia raportowane. Możliwe przesunięcia obiektów są oznaczane, nie ukrywane.
0.7: opcjonalny lokalny OCR oraz heurystyczna klasyfikacja tekstu; nie jest to interpretacja symboli spawalniczych ani dowód poprawności tolerancji.
0.8: analiza folderów, dopasowanie po jawnie opisanym numerze rysunku lub nazwie bez sufiksu rewizji, duplikaty do sprawdzenia; wszystkie strony do limitu 20, do 200 rysunków na folder; CSV/XLSX/HTML/PDF.
Kreskowania i cienkie linie nie są automatycznie pomijane, by nie ukryć rzeczywistych zmian. Nie sumować wyników rastrowych, wektorowych i OCR. Zmiana skali jest jawna. Wektory CAD nie używają masek ani wyrównania rastrowego. Brak różnic nie oznacza zatwierdzenia dokumentacji produkcyjnej. Testy syntetyczne. Porównania z rzeczywistymi rysunkami i ZGmax wymagają dodatkowej walidacji.
""",encoding='utf-8')
print('Applied 0.8 beta patches.')
