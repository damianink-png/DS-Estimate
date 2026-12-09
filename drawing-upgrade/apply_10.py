"""Apply 0.10 changes to prepared 0.9 source."""
from pathlib import Path
import json

def replace(path,old,new):
    p=Path(path);s=p.read_text(encoding='utf-8')
    if s.count(old)!=1:raise RuntimeError(f'{path}: expected one matching source fragment: {old[:120]}')
    p.write_text(s.replace(old,new),encoding='utf-8')

replace('engine.py',"d=read_cad(p); return Document(p,list(d.layout_names()),'cad')","d=read_cad(p); names=list(d.layout_names()); names.sort(key=lambda n:(not bool(len(d.layout(n))),n.casefold()!='model')); return Document(p,names,'cad')")
replace('engine.py','    ah,aw=a.shape; bh,bw=b.shape;', '''    from session10 import exact_translation
    proved=exact_translation(a,b)
    if proved is not None:return proved
    ah,aw=a.shape; bh,bw=b.shape;''')
replace('engine.py','    da=cv2.distanceTransform(1-ia,cv2.DIST_L2,5); db=cv2.distanceTransform(1-ib,cv2.DIST_L2,5)\n    add=(ib>0)&(da>tolerance); rem=(ia>0)&(db>tolerance)', '''    # Exact equivalent of the distance threshold for 0 and 1 px, without float maps.
    if tolerance==0:
        add=(ib>0)&(ia==0);rem=(ia>0)&(ib==0)
    elif tolerance==1:
        k=cv2.getStructuringElement(cv2.MORPH_CROSS,(3,3))
        add=(ib>0)&(cv2.dilate(ia,k)==0);rem=(ia>0)&(cv2.dilate(ib,k)==0)
    else:
        da=cv2.distanceTransform(1-ia,cv2.DIST_L2,5);db=cv2.distanceTransform(1-ib,cv2.DIST_L2,5)
        add=(ib>0)&(da>tolerance);rem=(ia>0)&(db>tolerance)
        del da,db''')
replace('engine.py','    union=(add|rem).astype(np.uint8); dil=cv2.dilate(union,np.ones((13,13),np.uint8)); n,labels,st,_=cv2.connectedComponentsWithStats(dil,8); changes=[]','''    union=(add|rem).astype(np.uint8);changes=[]
    if not union.any():return Result(name,out,changes,q,method,0,0,T.copy(),M.copy())
    dil=cv2.dilate(union,np.ones((13,13),np.uint8));n,labels,st,_=cv2.connectedComponentsWithStats(dil,8)''')

replace('bridge.py','import refine as REF','import refine as REF\nimport session10 as S10')
replace('bridge.py',"'version':'0.9.0'","'version':'0.10.0'")
replace('test_bridge.py',"['version']=='0.9.0'","['version']=='0.10.0'")
replace('bridge.py',"    if op=='result_image':",'''    if op=='save_session':return S10.save_session(req,cache)
    if op=='load_session':return S10.load_session(req,cache)
    if op=='match_pages':return S10.page_proposals(req['paths'],cache)
    if op=='result_layers':
        data=read_json(cache/'manifest.json');i=int(req['index'])
        if not 0<=i<len(data['results']):raise ValueError('Nieprawidłowy wynik.')
        a,b=S10.aligned_layers(data,i,cache)
        return dict(a=png(a),b=png(b),width=a.shape[1],height=a.shape[0])
    if op=='result_image':''')
replace('bridge.py',"d,im=render(req['doc'],s['dpi']);return dict(name=d.path.name,pages=d.pages,kind=d.kind,width=im.shape[1],height=im.shape[0],src=png(im))",'''d,im=S10.cached_render(req['doc'],s['dpi'],cache);return dict(name=d.path.name,pages=d.pages,kind=d.kind,width=im.shape[1],height=im.shape[0],src=png(im),fingerprint=S10.fingerprint(d.path))''')
replace('bridge.py',"specs=req['docs']; docs,imgs=zip(*(render(d,s['dpi']) for d in specs));a,b=imgs",'''specs=req['docs']; fingerprints=[S10.fingerprint(d['path']) for d in specs]
    if any(d.get('fingerprint') and d['fingerprint']!=f for d,f in zip(specs,fingerprints)):
        raise ValueError('Plik źródłowy zmienił się. Wczytaj ponownie.')
    docs,imgs=zip(*(S10.cached_render(d,s['dpi'],cache) for d in specs));a,b=imgs
    if fingerprints!=[S10.fingerprint(d['path']) for d in specs]:raise ValueError('Plik zmienił się podczas odczytu.')''')
replace('bridge.py',"""    for i,(r,t) in enumerate(pairs):
        x,y,u,v=r;X,Y,U,V=t;res.append(E.compare(a[y:v,x:u],b[Y:V,X:U],f'Rzut {i+1}',local=True,**common))""","""    def compare_pair(item):
        i,(r,t)=item;x,y,u,v=r;X,Y,U,V=t
        return E.compare(a[y:v,x:u],b[Y:V,X:U],f'Rzut {i+1}',local=True,**common)
    # Bound parallelism and RAM. Preserve order and do not split individual geometry.
    pixels=sum((r[2]-r[0])*(r[3]-r[1])+(t[2]-t[0])*(t[3]-t[1]) for r,t in pairs)
    if len(pairs)>1 and pixels<12_000_000:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=min(3,len(pairs))) as pool:res.extend(pool.map(compare_pair,enumerate(pairs)))
    else:res.extend(map(compare_pair,enumerate(pairs)))""")
replace('bridge.py','    results=[]\n    for i,r in enumerate(res):','''    if fingerprints!=[S10.fingerprint(d['path']) for d in specs]:raise ValueError('Źródło zmieniło się podczas porównania.')
    annotations=[]
    if all(d.kind=='pdf' for d in docs):
        try:annotations=S10.pdf_annotations(docs,[int(d.get('page',0)) for d in specs])
        except Exception as e:note+=' Tabliczka: '+str(e)
    layers=S10.layer_specs(res,raster,pairs)
    results=[]
    for i,r in enumerate(res):''')
replace('bridge.py','width=r.image.shape[1],height=r.image.shape[0]))','width=r.image.shape[1],height=r.image.shape[0],layer=layers[i]))')
replace('bridge.py',"data=dict(results=results,note=note,meta=dict(docs=specs,settings=s,pairs=pairs,ignores=ignores,anchors=req.get('anchors',[]),note=note));","data=dict(results=results,note=note,annotations=annotations,meta=dict(docs=specs,fingerprints=fingerprints,settings=s,pairs=pairs,ignores=ignores,anchors=req.get('anchors',[]),annotations=annotations,note=note));")

# Actual desktop can open source files passed as arguments; useful also for automated UI verification.
replace('src-tauri/src/main.rs','fn main() {','''#[tauri::command]
fn startup_files() -> Vec<String> {
    std::env::args_os().skip(1).filter_map(|arg| {
        let p = std::path::PathBuf::from(arg);
        if p.is_file() { Some(p.to_string_lossy().into_owned()) } else { None }
    }).take(2).collect()
}
fn main() {''')
replace('src-tauri/src/main.rs','tauri::generate_handler![engine]','tauri::generate_handler![engine,startup_files]')

replace('src/App.svelte',"  import Drawing from './Drawing.svelte';","  import Drawing from './Drawing.svelte';\n  import CompareModes from './CompareModes.svelte';")
replace('src/App.svelte',"  let sync=$state(false)","""  let viewMode=$state('Różnice'),layers=$state(null),blend=$state(50),splitPos=$state(50),showMarks=$state(true),annotations=$state([]),pageSuggestions=$state(null);
  const modes=['Różnice','Obok siebie','Nakładanie','Suwak','Migawka','Stara rewizja','Nowa rewizja'];
  let resultMarks=$derived(showMarks?changes.map(c=>({rect:[c.x,c.y,c.x+c.w,c.y+c.h],color:'#b8861b',label:String(c.index+1)})):[]);
  let sync=$state(false)""")
replace('src/App.svelte',"docs.map(d=>({path:d.path,page:d.page}))","docs.map(d=>({path:d.path,page:d.page,fingerprint:d.fingerprint}))")
replace('src/App.svelte',"function invalidate(){results=[];resultImage=null;","function invalidate(){results=[];resultImage=null;layers=null;viewMode='Różnice';annotations=[];")
replace('src/App.svelte',"function clearAreas(){anchors=[[],[]];pointMode=false;pairs=[];","function clearAreas(){anchors=[[],[]];pointMode=false;pageSuggestions=null;pairs=[];")
replace('src/App.svelte',"onMount(()=>{let stop;let disposed=false;","onMount(()=>{let stop;let disposed=false;invoke('startup_files').then(p=>{if(p?.length&&!disposed)drop(p)}).catch(()=>{});")
replace('src/App.svelte',"results=d.results;resultNote=d.note;","results=d.results;resultNote=d.note;annotations=d.annotations||[];")
replace('src/App.svelte',"await showResult(0);tab='Wyniki';","const first=d.results.findIndex(r=>r.unit==='piksele'&&r.changes.length);const local=d.results.findIndex(r=>r.unit==='piksele'&&r.name.startsWith('Rzut '));await showResult(first>=0?first:local>=0?local:0);tab='Wyniki';")
replace('src/App.svelte',"async function showResult(i){resultIndex=i;focus=null;focusKey++;resultImage=null;","async function showResult(i){resultIndex=i;focus=null;focusKey++;resultImage=null;layers=null;viewMode='Różnice';")
replace('src/App.svelte',"  async function selectResult(i){",'''  async function selectMode(m){
    if(m==='Różnice'){viewMode=m;return;}
    if(!current?.layer){error='Wynik nie ma wspólnego układu obrazu. Wybierz wynik rastrowy.';return;}
    if(layers){viewMode=m;return;}
    await task('Przygotowywanie wyrównanych obrazów…',async()=>{layers=await call('result_layers',{index:resultIndex});viewMode=m;status='Podgląd zgodny z transformacją porównania.';});
  }
  async function matchPages(){await task('Dopasowywanie stron / układów…',async()=>{pageSuggestions=await call('match_pages',{paths:docs.map(d=>d.path)});status='Sprawdź proponowane pary stron. Niepewne pozostawiono do ręcznej decyzji.';});}
  async function openPair(p){await task('Wczytywanie pary stron…',async()=>{docs=await Promise.all([loadOne(0,docs[0].path,p.a),loadOne(1,docs[1].path,p.b)]);const previous=pageSuggestions;clearAreas();pageSuggestions=previous;status='Wczytano proponowaną parę.';});}
  async function saveSession(){try{const folder=await open({directory:true,multiple:false});if(folder)await task('Zapisywanie sesji…',async()=>{const d=await call('save_session',{folder,spec:spec()});status='Zapisano '+d.path;});}catch(e){error=String(e);}}
  async function restoreSession(){try{const path=await open({multiple:false,filters:[{name:'Sesja DS',extensions:['json']}]});if(path)await task('Otwieranie sesji…',async()=>{const {spec:s}=await call('load_session',{path});const next=await Promise.all(s.docs.map((d,i)=>loadOne(i,d.path,d.page,s.settings.dpi)));settings={...settings,...s.settings};docs=next;clearAreas();pairs=s.pairs||[];ignores=s.ignores||[[],[]];anchors=s.anchors?.length?s.anchors:[[],[]];tab='Porównanie';status='Przywrócono ustawienia i obszary. Uruchom analizę.';});}catch(e){error=String(e);}}
  async function selectResult(i){''')
replace('src/App.svelte','<span class="version">0.9 beta</span>','<span class="version">0.10 beta</span>')
replace('src/App.svelte','      <div class="section-label">02 / WYRÓWNANIE RZUTÓW</div>','''      <div class="session-buttons"><button disabled={!ready||busy} onclick={saveSession} title="Zapisz ustawienia, pliki i pary">Zapisz sesję</button><button disabled={busy} onclick={restoreSession}>Otwórz</button></div>
      {#if ready&&(docs[0].pages.length>1||docs[1].pages.length>1)}<button class="action" disabled={busy} onclick={matchPages}>⇄ <span>Dopasuj strony</span></button>{/if}
      {#if pageSuggestions}<div class="proposal"><b>Propozycje stron: {pageSuggestions.pairs.length}</b><div class="page-pairs">{#each pageSuggestions.pairs as p}<button disabled={busy} onclick={()=>openPair(p)}>A {p.a+1} → B {p.b+1} · {Math.round(p.quality*100)}%</button>{/each}</div><small>Bez pary: A {pageSuggestions.unmatchedA.length} · B {pageSuggestions.unmatchedB.length}</small></div>{/if}
      <div class="section-label">02 / WYRÓWNANIE RZUTÓW</div>''')
replace('src/App.svelte','<article class="panel drawing-card full"><Drawing image={resultImage} marks={changes.map(c=>({rect:[c.x,c.y,c.x+c.w,c.y+c.h],color:\'#b8861b\',label:String(c.index+1)}))} {focus} {focusKey}/></article>', '''{#if current}<div class="view-controls" aria-label="Tryb podglądu">
      <div class="mode-buttons">{#each modes as m}<button class:chosen={viewMode===m} disabled={busy||(m!=='Różnice'&&!current.layer)} onclick={()=>selectMode(m)}>{m}</button>{/each}</div>
      <label class="toggle"><input type="checkbox" bind:checked={showMarks}/> Oznaczenia</label>
      {#if viewMode==='Nakładanie'}<label class="range-control">Przezroczystość B <input aria-label="Przezroczystość B" type="range" min="0" max="100" bind:value={blend}/> {blend}%</label>{/if}
      {#if viewMode==='Suwak'}<label class="range-control">A <input aria-label="Położenie suwaka" type="range" min="0" max="100" bind:value={splitPos}/> B · {splitPos}%</label>{/if}
    </div>{/if}
    <article class="panel drawing-card full">{#if viewMode==='Różnice'||!layers}<Drawing image={resultImage} marks={resultMarks} {focus} {focusKey}/>{:else}<CompareModes {layers} mode={viewMode} {blend} split={splitPos} {focus} {focusKey} marks={resultMarks} {showMarks}/>{/if}</article>''')
replace('src/App.svelte','<input placeholder="Szukaj zmiany…" bind:value={query}/>','''{#if annotations.length}<details class="metadata"><summary>Tabliczka – {annotations.length} możliwych zmian</summary>{#each annotations as a}<div><b>{a.field}</b><small>{a.old||'—'} → {a.new||'—'}</small></div>{/each}<small>Odczyt tekstowy do sprawdzenia.</small></details>{/if}<input placeholder="Szukaj zmiany…" bind:value={query}/>''')
# The actual current notes about source views are not misleading.
replace('src/App.svelte','Zaznacz odpowiadające sobie rzuty lub wykryj je automatycznie.','Zaznacz rzuty lub wykryj je automatycznie. Suwak i nakładanie są w Wynikach.')

p=Path('src/style.css')
with p.open('a',encoding='utf-8') as f:f.write("""
.view-controls{display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin:0 0 10px;padding:8px;background:var(--surface);border:1px solid var(--line);border-radius:8px}
.mode-buttons{display:flex;flex-wrap:wrap;gap:4px;flex:1}
.mode-buttons button{padding:7px 10px;font-size:12px;white-space:nowrap;background:transparent}
.mode-buttons button.chosen{background:#397de6;color:white;border-color:#397de6}
.range-control{display:flex;align-items:center;gap:8px;font-size:12px;color:var(--muted);flex-basis:100%}
.range-control input[type=range]{accent-color:#397de6;padding:0;width:min(460px,65%)}
.session-buttons{display:flex;gap:5px}.session-buttons button{flex:1;padding:6px 4px;font-size:11px}
.page-pairs{display:grid;max-height:120px;overflow:auto;gap:3px;margin:6px 0}
.metadata{padding:8px;border:1px solid var(--line);border-radius:6px;font-size:12px}.metadata div{padding:5px 0;border-bottom:1px solid var(--line)}.metadata small{display:block;color:var(--muted)}
""")
for path in ('package.json','src-tauri/tauri.conf.json'):
    p=Path(path);d=json.loads(p.read_text(encoding='utf-8'));d['version']='0.10.0';p.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
replace('src-tauri/Cargo.toml','version = "0.9.0"','version = "0.10.0"')
p=Path('README.md');s=p.read_text(encoding='utf-8').replace('0.9 beta','0.10 beta',1)
p.write_text(s+"""
## 0.10 beta
- Wyniki: różnice, wyrównane rysunki obok siebie (zsynchronizowane pan/zoom), nakładanie z przezroczystością, suwak podziału, migawka, stara i nowa rewizja. Warstwy odtwarzane z tych samych transformacji co analiza. Natywny wynik CAD WCS nie ma warstw rastrowych w tym układzie; wybierz wynik rastrowy.
- Dokładny szybki test identyczności pikseli i pełnego przesunięcia; nie zastępuje niezależnej analizy wektorowej. Mniej map odległości przy tolerancji 0–1 px; kontrolowana równoległość do 3 rzutów; cache renderowania w katalogu sesji, klucz SHA-256, limit 256 MiB/32 stron.
- Zapis i odczyt sesji (ścieżki, ustawienia, obszary, punkty, odciski SHA-256). Wyniki po odtworzeniu przeliczane. Propozycje dopasowania stron, bez automatycznego zatwierdzania; niepewne strony pozostają do sprawdzenia.
- Pomocnicza analiza tekstowej tabliczki rysunkowej. Nie jest pełną analizą BOM ani graficznych symboli technicznych.
- Niezależne testy na publicznych plikach, bez nadawania nieoznaczonym zmianom statusu poprawnych. Testy GUI mogą używać uruchomionej aplikacji i mechanizmu CDP WebView2 wyłącznie na runnerze testowym.
""",encoding='utf-8')
print('Applied 0.10')
