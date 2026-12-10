from pathlib import Path
import json
def replace(path,old,new):
    p=Path(path);s=p.read_text(encoding='utf-8')
    if s.count(old)!=1:raise RuntimeError(f'{path}: expected one occurrence: {old[:120]}')
    p.write_text(s.replace(old,new),encoding='utf-8')

replace('bridge.py','import series15 as S15','import series15 as S15\nimport detail16 as D16')
replace('bridge.py',"'version':'0.15.0'","'version':'0.16.0'")
replace('test_bridge.py',"['version']=='0.15.0'","['version']=='0.16.0'")
replace('bridge.py',"    if op=='result_layers':",'''    if op=='source_detail':
        data=read_json(cache/'manifest.json')
        return D16.details(data,int(req['index']),req['region'],str(req.get('mode','vector')))
    if op=='result_layers':''')
replace('bridge.py',"despeckle=bool(s.get('despeckle',False)))","despeckle=bool(s.get('despeckle',False)),gpuCheck=bool(s.get('gpuCheck',False)),symbolCheck=bool(s.get('symbolCheck',True)))")
replace('bridge.py',"common=dict(allow_scale=s['scale'],tolerance=s['tolerance'],min_pixels=s['noise'])","common=dict(allow_scale=s['scale'],tolerance=s['tolerance'],min_pixels=s['noise'],gpu_check=s['gpuCheck'])")
replace('bridge.py',"    layers=S10.layer_specs(res,raster,pairs)","""    if s['symbolCheck'] and all(d.kind in ('pdf','cad') for d in docs):
        try:
            sr,snote=D16.symbol_changes(docs,[int(d.get('page',0)) for d in specs]);annotations.extend(sr);note+=' '+snote
        except Exception as e:note+=' Symbole nieocenione: '+str(e)
    layers=S10.layer_specs(res,raster,pairs)""")
replace('engine.py','mask_b=(),allow_scale=False,manual=None):','mask_b=(),allow_scale=False,manual=None,gpu_check=False):')
replace('engine.py','    elif tolerance==1:\n        k=cv2.getStructuringElement',"""    elif tolerance==1 and gpu_check:
        from accel16 import verify_opencl
        add,rem,gpu_note=verify_opencl(ia,ib);method+=' • '+gpu_note
    elif tolerance==1:
        k=cv2.getStructuringElement""")

replace('src/App.svelte','despeckle:false','despeckle:false,gpuCheck:false,symbolCheck:true')
replace('src/App.svelte',"  let displayLayers=$derived","""  let detail=$state(null),detailZoom=$state(1);
  async function sourceDetail(mode){
    if(!current?.layer)return;
    const rect=focus||[0,0,current.width,current.height];
    const pad=Math.max(15,Math.round(Math.max(rect[2]-rect[0],rect[3]-rect[1])*.15));
    const region=focus?[Math.max(0,rect[0]-pad),Math.max(0,rect[1]-pad),Math.min(current.width,rect[2]+pad),Math.min(current.height,rect[3]+pad)]:rect;
    await task('Renderowanie fragmentów źródłowych…',async()=>{detail=await call('source_detail',{index:resultIndex,region,mode});detailZoom=1;status=detail.note;});
  }
  let displayLayers=$derived""")
replace('src/App.svelte',"function invalidate(){identity='';","function invalidate(){detail=null;identity='';")
replace('src/App.svelte',"async function showResult(i){activeChange=-1;","async function showResult(i){detail=null;activeChange=-1;")
replace('src/App.svelte',"if(e.key==='Escape'&&expanded)","if(e.key==='Escape'&&detail){detail=null;return;}if(e.key==='Escape'&&expanded)")
replace('src/App.svelte','<button disabled={busy||!current.layer} onclick={detached}>Drugi monitor</button>','''<button disabled={busy||!current.layer} onclick={detached}>Drugi monitor</button>
        <button disabled={busy||!current.layer} onclick={()=>sourceDetail('vector')} title="Wektory oryginalnego PDF lub ścieżki CAD w osobnym podglądzie">Wektory źródłowe</button>
        <button disabled={busy||!current.layer} onclick={()=>sourceDetail('tile')} title="Renderowanie fragmentu PDF przy większym DPI">Detal HD</button>''')
replace('src/App.svelte','<svelte:window onkeydown={globalKey}/>','''<svelte:window onkeydown={globalKey}/>
{#if detail}
  <section class="source-detail" role="dialog" aria-modal="true" aria-label="Fragmenty źródłowe">
    <div class="detail-toolbar"><b>Fragmenty źródłowe A / B</b><span>Oryginalna orientacja i skala</span><button onclick={()=>detailZoom=Math.max(1,detailZoom/1.5)}>−</button><button onclick={()=>detailZoom=1}>{Math.round(detailZoom*100)}%</button><button onclick={()=>detailZoom=Math.min(8,detailZoom*1.5)}>＋</button><button onclick={()=>detail=null}>Zamknij · Esc</button></div>
    <div class="detail-panes">{#each [detail.a,detail.b] as d,i}<div class="detail-side"><b>{i?'B · Nowa rewizja':'A · Stara rewizja'}</b><small>{d.note}</small><div class="detail-scroll">{#if d.src}<img src={d.src} alt={i?'Źródło B':'Źródło A'} style:width={detailZoom*100+'%'}/>{:else}<p>Brak dostępnego fragmentu.</p>{/if}</div></div>{/each}</div>
    <small>{detail.note}</small>
  </section>
{/if}''')
replace('src/App.svelte',"['despeckle','Pomocnicze oczyszczanie skanu','Usuwa izolowane komponenty 1–2 px tylko w dodatkowym wyniku. Może ukryć drobne oznaczenia.']","['despeckle','Pomocnicze oczyszczanie skanu','Usuwa izolowane komponenty 1–2 px tylko w dodatkowym wyniku. Może ukryć drobne oznaczenia.'],['symbolCheck','Pomocniczy odczyt symboli technicznych','Ramki i glify tolerancji, natywne obiekty CAD, trójkątne ścieżki spoin przy a/z. Wymaga ręcznej weryfikacji.'],['gpuCheck','Test OpenCL GPU','Eksperymentalna walidacja masek dla tolerancji 1 px. Wynik CPU jest zawsze zachowany.']")
replace('src/App.svelte','<span class="version">0.15 beta</span>','<span class="version">0.16 beta</span>')
with Path('src/style.css').open('a',encoding='utf-8') as f:f.write("""
.source-detail{position:fixed;inset:0;z-index:3000;background:var(--surface);color:var(--text);display:flex;flex-direction:column;gap:8px;padding:12px;box-sizing:border-box}
.detail-toolbar{display:flex;flex-wrap:wrap;gap:8px;align-items:center}.detail-toolbar span{margin-right:auto;font-size:12px;color:var(--muted)}
.detail-panes{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;min-height:0;flex:1}
.detail-side{display:flex;flex-direction:column;gap:6px;min-height:0;min-width:0;border:1px solid var(--line);padding:8px;border-radius:6px}.detail-side small,.source-detail>small{font-size:12px;color:var(--muted)}
.detail-scroll{overflow:auto;min-height:0;flex:1;background:white;color:#444}.detail-scroll img{display:block;max-width:none;height:auto}
""")
for path in ('package.json','src-tauri/tauri.conf.json'):
    p=Path(path);d=json.loads(p.read_text(encoding='utf-8'));d['version']='0.16.0';p.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
replace('src-tauri/Cargo.toml','version = "0.15.0"','version = "0.16.0"')
p=Path('README.md');s=p.read_text(encoding='utf-8').replace('0.15 beta','0.16 beta',1)
p.write_text(s+"""
## 0.16 beta
- Osobny podgląd fragmentów źródłowych A/B, powiązany z wybraną zmianą. PDF: SVG z oryginalnymi ścieżkami i glifami, odfiltrowane aktywne/obce odwołania, awaryjnie PNG. Detal HD: bezpośrednio renderowany fragment PDF do 1200 DPI / ok. 2048 px. Widok źródłowy, nie wyrównany overlay. CAD: SVG odcinków i aproksymowanych krzywych (bez pełnej teksturacji/tekstów/stylów), nadal wymaga zwykłego renderowania CAD dla transformacji. Pełna analiza raster nadal korzysta z całych arkuszy.
- Pomocnicza identyfikacja jawnych ramek z glifem GD&T, natywnych obiektów TOLERANCE i nazwanych bloków spoin w CAD oraz trójkątnych ścieżek w pobliżu opisów a/z w PDF. Nie jest pełną interpretacją symboli ani ich powiązań z detalami. Nie ukrywa zmian.
- Opcjonalny test OpenCL: sprawdzenie urządzenia GPU i zgodności masek dla tolerancji 1 px, porównanie czasów z CPU; wynik CPU jest referencyjny. Bez gwarancji przyspieszenia, domyślnie wyłączony.
""",encoding='utf-8')


replace('bridge.py',"    if op=='source_detail':",'''    if op=='hd_compare':
        return D16.hd_compare(read_json(cache/'manifest.json'),int(req.get('dpi',400)),int(req.get('tolerance',1)))
    if op=='source_detail':''')
replace('src/App.svelte','let detail=$state(null),detailZoom=$state(1);','''let detail=$state(null),detailZoom=$state(1),hd=$state(null),hdDpi=$state(400),hdOpen=$state(false);
  async function runHD(){await task('Analiza HD kafelkami…',async()=>{hd=await call('hd_compare',{dpi:Number(hdDpi),tolerance:settings.tolerance});status=hd.note;});}
''')
replace('src/App.svelte',"function invalidate(){detail=null;","function invalidate(){detail=null;hd=null;hdOpen=false;")
replace('src/App.svelte',"if(e.key==='Escape'&&detail)","if(e.key==='Escape'&&hdOpen){hdOpen=false;return;}if(e.key==='Escape'&&detail)")
replace('src/App.svelte',">Detal HD</button>",'''>Detal HD</button><button disabled={busy||!docs.every(d=>d?.kind==='pdf')} onclick={()=>hdOpen=true}>Analiza HD</button>''')
replace('src/App.svelte','{#if detail}\n  <section class="source-detail"', '''{#if hdOpen}
  <section class="source-detail" role="dialog" aria-modal="true" aria-label="Analiza HD całego PDF">
    <div class="detail-toolbar"><b>Analiza HD całego PDF</b><span>Bez wyrównania arkuszy</span><button onclick={()=>hdOpen=false}>Zamknij · Esc</button></div>
    <p>Porównywanie równych formatów stron bez wyrównania, par rzutów i masek. Dodatkowy wynik niezależny od analizy głównej.</p>
    <label>Rozdzielczość <select aria-label="DPI analizy HD" bind:value={hdDpi} disabled={busy}><option value={200}>200 DPI</option><option value={300}>300 DPI</option><option value={400}>400 DPI</option><option value={600}>600 DPI</option></select></label>
    <button class="primary" disabled={busy} onclick={runHD}>Oblicz różnice kafelkami</button>
    {#if hd}<p>{hd.width} × {hd.height} px · {hd.dpi} DPI · {hd.changedTiles} / {hd.tiles} zmienionych kafelków</p><p>Dodano: {hd.added} px · Usunięto: {hd.removed} px</p><div class="hd-rows">{#each hd.rows as r}<div class="setting"><span>X {r.x}, Y {r.y} · {r.width} × {r.height} px</span><span>+{r.added} / −{r.removed}</span></div>{/each}</div><small>{hd.note}</small>{/if}
  </section>
{/if}
{#if detail}
  <section class="source-detail"''')
with Path('src/style.css').open('a',encoding='utf-8') as f:f.write('\n.hd-rows{overflow:auto;min-height:0;flex:1}.source-detail p{margin:4px 0}\n')
with Path('README.md').open('a',encoding='utf-8') as f:f.write('\n- Analiza HD całych równych stron PDF bez wyrównania, do 150 mln pikseli, 200–600 DPI. Natywne renderowanie kafelków z halo i liczenie rdzeni. Osobny wynik, bez masek i par rzutów, nie zastępuje zwykłego porównania.\n')


replace('bridge.py',"""    elif s['vector'] and {d.kind for d in docs}=={'pdf','cad'}:
        if pairs or any(ignores):note='Mieszane PDF/CAD: odcinki dostępne dla całego arkusza, bez masek i par rzutów. Pozostawiono pełny raster.'
        else:
            try:
                mr,note=M14.mixed_compare(docs,[int(d.get('page',0)) for d in specs],imgs,raster[0],s['dpi'],s['vectorTolerance']);res.append(mr)
                try:
                    cr,cnote=M14.mixed_compare(docs,[int(d.get('page',0)) for d in specs],imgs,raster[0],s['dpi'],s['vectorTolerance'],curves=True);res.append(cr);note+=' '+cnote
                except Exception as e:note+=' Krzywe nieporównane: '+str(e)
            except Exception as e:note='Nie wykonano porównania odcinków PDF/CAD: '+str(e)""","""    elif s['vector'] and {d.kind for d in docs}=={'pdf','cad'}:
        note=''
        if pairs or any(ignores):note='Mieszane PDF/CAD: porównanie wektorowe tylko wewnątrz jawnych par rzutów. Poza nimi pozostawiono pełny raster. '
        try:
            pages=[int(d.get('page',0)) for d in specs]
            prepared=M14.prepare_items(docs,pages,imgs,s['dpi'])
            tasks=list(zip(raster[1:],pairs)) if pairs else [(raster[0],None)] if not any(ignores) else []
            for rr,region in tasks:
                for curves in (False,True):
                    try:
                        result,n=M14.mixed_compare(docs,pages,imgs,rr,s['dpi'],s['vectorTolerance'],curves=curves,region=region,prepared=prepared);res.append(result);note+=' '+n
                    except Exception as e:note+=' '+rr.name+': '+str(e)
        except Exception as e:note+=' Nie wykonano porównania PDF/CAD: '+str(e)""")
with Path('README.md').open('a',encoding='utf-8') as f:f.write('\n- Mieszane PDF/CAD: odcinki i ścieżki także dla ręcznie potwierdzonych par rzutów. Niskie pokrycie jest sygnalizowane w każdym wyniku; porównanie poza parami/maskami pozostaje rastrowe.\n')

# Use the same crop and transformation for the preview and all comparison modes.
replace('bridge.py', "('detect','find','compare')", "('detect','find','compare','preview_view')")
replace('bridge.py',"""    # Clear previous manifest before beginning a new comparison; incomplete results cannot be exported.
    (cache/'manifest.json').unlink(missing_ok=True)
    for p in cache.glob('result_*.png'):p.unlink()
""",'')
replace('bridge.py',"""    res=[E.compare(a,b,'Arkusz – poza parami rzutów' if pairs else 'Cały arkusz',auto=s['auto'],mask_a=ignores[0]+[p[0] for p in pairs],mask_b=ignores[1]+[p[1] for p in pairs],manual=manual,**common)]
    def compare_pair(item):
        i,(r,t)=item;x,y,u,v=r;X,Y,U,V=t
        return E.compare(a[y:v,x:u],b[Y:V,X:U],f'Rzut {i+1}',local=True,**common)
""","""    view_points=req.get('viewPoints',[])
    if not isinstance(view_points,list) or len(view_points)>len(pairs):
        raise ValueError('Nieprawidłowe punkty par rzutów.')
    view_transforms={}
    for i,points in enumerate(view_points):
        if points is None:
            continue
        try:
            view_transforms[i]=S10.view_transform(pairs[i],points,s['scale'])
        except ValueError as exc:
            raise ValueError(f'Rzut {i+1}: {exc}') from exc

    def compare_pair(i):
        crops=tuple(im[y:v,x:u] for im,(x,y,u,v) in zip(imgs,pairs[i]))
        result=E.compare(*crops,f'Rzut {i+1}',local=True,manual=view_transforms.get(i),**common)
        return result,crops

    if op=='preview_view':
        i=int(req['index'])
        if not 0<=i<len(pairs):
            raise ValueError('Nieprawidłowa para rzutów.')
        result,crops=compare_pair(i)
        h,w=result.image.shape[:2]
        return dict(a=png(E.warp(crops[0],result.transform_a,(h,w))),
                    b=png(E.warp(crops[1],result.transform_b,(h,w))),
                    diff=png(result.image),width=w,height=h,method=result.method)

    # Invalidate the previous result only when starting the actual comparison.
    (cache/'manifest.json').unlink(missing_ok=True)
    for p in cache.glob('result_*.png'):p.unlink()
    res=[E.compare(a,b,'Arkusz – poza parami rzutów' if pairs else 'Cały arkusz',auto=s['auto'],mask_a=ignores[0]+[p[0] for p in pairs],mask_b=ignores[1]+[p[1] for p in pairs],manual=manual,**common)]
    def pair_result(i):
        return compare_pair(i)[0]
""")
replace('bridge.py','pool.map(compare_pair,enumerate(pairs))','pool.map(pair_result,range(len(pairs)))')
replace('bridge.py','map(compare_pair,enumerate(pairs))','map(pair_result,range(len(pairs)))')
replace('bridge.py',"""    data=dict(results=results,note=note,annotations=annotations,meta=dict(docs=specs,fingerprints=fingerprints,settings=s,pairs=pairs,ignores=ignores,anchors=req.get('anchors',[]),annotations=annotations,note=note));data['identity']=I13.result_identity(data)""","""    data=dict(results=results,note=note,annotations=annotations,meta=dict(docs=specs,fingerprints=fingerprints,settings=s,pairs=pairs,ignores=ignores,anchors=req.get('anchors',[]),annotations=annotations,note=note))
    if view_transforms:
        data['meta']['viewPoints']=view_points
    data['identity']=I13.result_identity(data)""")

replace('src/App.svelte','  function anchorsReady(){','''  let viewPoints=$state([]), viewTarget=$state(null), viewDraft=$state([[],[]]);
  let viewFocusKey=$state(0), viewFocus=$state(null), viewPreview=$state(null), previewBlend=$state(50);
  let batchFilter=$state('');
  let batchStatuses=$derived([...new Set(batchRows.map(row=>row.status))]);

  function openViewDialog(dialog){dialog.showModal();}
  function editView(i){
    const saved=viewPoints[i];
    viewTarget=i;
    viewDraft=saved?$state.snapshot(saved):[[],[]];
    viewFocus=pairs[i];matchFocus=null;
    viewFocusKey++;
    error='';
    status=`Rzut ${i+1}. Wskaż 2 odpowiadające punkty wewnątrz obu zaznaczeń.`;
  }
  function setViewPoint(side,p){
    if(busy||viewDraft[side].length===2)return;
    const [x,y,u,v]=pairs[viewTarget][side];
    if(p[0]<x||p[0]>=u||p[1]<y||p[1]>=v){
      error='Wskaż punkt wewnątrz zaznaczenia rzutu.';
      return;
    }
    viewDraft[side]=[...viewDraft[side],p];error='';
  }
  function saveView(){
    viewPoints=pairs.map((_,i)=>i===viewTarget?$state.snapshot(viewDraft):viewPoints[i]??null);
    status=`Zapisano punkty rzutu ${viewTarget+1}.`;
    viewTarget=null;viewFocus=null;
    invalidate();
  }
  function removeView(i){
    pairs=pairs.filter((_,j)=>i!==j);
    viewPoints=viewPoints.filter((_,j)=>i!==j);
    viewFocus=null;proposals=[];invalidate();
  }
  async function previewView(i){
    if(docs.some(d=>d?.dpi!==settings.dpi)){
      error='Zastosuj nowe DPI przed podglądem.';return;
    }
    await task('Przygotowywanie podglądu rzutu…',async()=>{
      const request=spec();
      if(viewTarget===i){
        request.viewPoints=pairs.map((_,j)=>j===i?$state.snapshot(viewDraft):viewPoints[j]??null);
      }
      const result=await call('preview_view',{...request,index:i});
      previewBlend=50;viewPreview={...result,index:i};
      status=result.method;
    });
  }

  function anchorsReady(){''')
replace('src/App.svelte','anchors:anchorsReady()?$state.snapshot(anchors):[]','anchors:anchorsReady()?$state.snapshot(anchors):[],viewPoints:$state.snapshot(viewPoints)')
replace('src/App.svelte','anchors=[[],[]];pointMode=false;pageSuggestions=null;','anchors=[[],[]];pointMode=false;viewPoints=[];viewTarget=null;viewFocus=null;viewPreview=null;pageSuggestions=null;')
replace('src/App.svelte','anchors=s.anchors?.length?s.anchors:[[],[]];','anchors=s.anchors?.length?s.anchors:[[],[]];viewPoints=s.viewPoints||[];')
replace('src/App.svelte',"""if(pointMode||anchors.some(p=>p.length)&&!anchorsReady())""","""if(viewTarget!==null||pointMode||anchors.some(p=>p.length)&&!anchorsReady())""")
replace('src/App.svelte',"""<div>Rzut {i+1}<button aria-label={`Usuń rzut ${i+1}`} disabled={busy} onclick={()=>{pairs=pairs.filter((_,j)=>i!==j);proposals=[];invalidate();}}>×</button></div>""","""<div class="view-row">
        <b>Rzut {i+1} · {viewPoints[i]?'ręcznie':'automatycznie'}</b>
        <div class="session-buttons">
          <button disabled={busy||pointMode||viewTarget!==null} onclick={()=>editView(i)} aria-label={`Ustaw punkty rzutu ${i+1}`}>Punkty</button>
          <button disabled={busy||pointMode||viewTarget!==null} onclick={()=>previewView(i)} aria-label={`Podgląd rzutu ${i+1}`}>Podgląd</button>
          <button aria-label={`Usuń rzut ${i+1}`} disabled={busy||viewTarget!==null} onclick={()=>removeView(i)}>×</button>
        </div>
      </div>""")
replace('src/App.svelte','      <div class="bottom-actions"><button class="primary"','''      {#if viewTarget!==null}
        <div class="proposal">
          <b>Rzut {viewTarget+1} · A {viewDraft[0].length}/2 · B {viewDraft[1].length}/2</b>
          <div class="session-buttons">
            {#each ['A','B'] as label,i}
              <button disabled={busy||!viewDraft[i].length} onclick={()=>viewDraft[i]=viewDraft[i].slice(0,-1)}>Cofnij {label}</button>
            {/each}
          </div>
          <div class="session-buttons">
            <button disabled={busy||viewDraft.some(points=>points.length!==2)} onclick={()=>previewView(viewTarget)}>Sprawdź nakładkę</button>
            <button disabled={busy||viewDraft.some(points=>points.length!==2)} onclick={saveView}>Zapisz punkty</button>
          </div>
          <div class="session-buttons">
            <button disabled={busy} onclick={()=>{viewTarget=null;viewFocus=null;error='';status='Anulowano edycję punktów rzutu.';}}>Anuluj</button>
            {#if viewPoints[viewTarget]}
              <button disabled={busy} onclick={()=>{viewPoints[viewTarget]=null;viewTarget=null;viewFocus=null;invalidate();error='';status='Przywrócono automatyczne wyrównanie rzutu.';}}>Przywróć automat</button>
            {/if}
          </div>
        </div>
      {/if}
      <div class="bottom-actions"><button class="primary"''')
replace('src/App.svelte','disabled={!ready||busy||proposals.length>0}','disabled={!ready||busy||proposals.length>0||viewTarget!==null}')
replace('src/App.svelte','disabled={!ready||busy} onclick={()=>startPoints(2)}','disabled={!ready||busy||viewTarget!==null} onclick={()=>startPoints(2)}')
replace('src/App.svelte','disabled={!ready||busy} onclick={()=>startPoints(3)}','disabled={!ready||busy||viewTarget!==null} onclick={()=>startPoints(3)}')
replace('src/App.svelte','onpoint={pointMode?p=>setPoint(i,p):null} points={anchors[i]} focus={i===1?matchFocus:null} focusKey={i===1?matchKey:0}', '''onpoint={viewTarget!==null?p=>setViewPoint(i,p):pointMode?p=>setPoint(i,p):null} points={viewTarget!==null?viewDraft[i]:anchors[i]} focus={viewFocus?.[i]||(i===1?matchFocus:null)} focusKey={viewFocus?viewFocusKey:(i===1?matchKey:0)}''')
replace('src/App.svelte','{#if hdOpen}\n  <section class="source-detail"', '''{#if viewPreview}
  <dialog class="source-detail view-dialog" aria-label="Wyrównanie rzutu" use:openViewDialog onclose={()=>viewPreview=null}>
    <div class="detail-toolbar">
      <b>Rzut {viewPreview.index+1} · {viewPreview.method}</b>
      <label>Przezroczystość B <input type="range" min="0" max="100" bind:value={previewBlend}/></label>
      <form method="dialog"><button>Zamknij podgląd · Esc</button></form>
    </div>
    <div class="view-preview"><CompareModes layers={viewPreview} mode="Nakładanie" blend={previewBlend}/></div>
  </dialog>
{/if}
{#if hdOpen}
  <section class="source-detail"''')
replace('src/App.svelte','batchRows=[];batchPath=\'\';const d=await call(\'batch\'','batchRows=[];batchPath=\'\';batchFilter=\'\';const d=await call(\'batch\'')
replace('src/App.svelte','{#each batchRows as r}', '''{#each batchRows.filter(r=>!batchFilter||r.status===batchFilter) as r}''')
replace('src/App.svelte','<p>Raport CSV, XLSX, HTML i PDF · {batchRows.length} pozycji.</p>', '''<p>Raport CSV, XLSX, HTML i PDF · {batchRows.length} pozycji.</p>
      <label>Status arkusza <select bind:value={batchFilter}>
        <option value="">Wszystkie</option>
        {#each batchStatuses as value}<option {value}>{value} ({batchRows.filter(r=>r.status===value).length})</option>{/each}
      </select></label>''')
with Path('src/style.css').open('a',encoding='utf-8') as f:
    f.write('\n.pair-list .view-row{display:block}.pair-list .view-row .session-buttons{justify-content:flex-start}.view-preview{flex:1;min-height:0;display:grid}.view-dialog{width:100%;height:100%;max-width:none;max-height:none;margin:0;border:0}\n')

replace('src/App.svelte','<label class="comment-edit">Status zmiany', '''{#if current.name.startsWith('OCR')}
  <p class="hint">Odczyt ze skanu. Potwierdź tekst lub wymiar w źródle A/B.</p>
{/if}
{#if current.layer}
  <button disabled={busy} onclick={()=>selectMode('Obok siebie')}>Pokaż detal A/B</button>
{/if}
<label class="comment-edit">Status zmiany''')
with Path('README.md').open('a',encoding='utf-8') as f:
    f.write("""
- Ręczne wyrównanie pary rzutów: zaznacz obszary A i B, dodaj parę i wybierz **Punkty** przy rzucie. Wskaż po dwa odpowiadające punkty, sprawdź nakładkę i zapisz. Opcja zmiany skali jest wspólna dla porównania. Punkty par są zapisywane w sesji.
- Wyniki porównania folderów można filtrować według statusu. Wybrany detal można otworzyć w wyrównanym widoku A/B.
""")

replace('bridge.py',"    if op=='result_layers':",'''    if op=='view_sheet':
        a,b=S10.view_sheet(read_json(cache/'manifest.json'),cache)
        return dict(a=png(a),b=png(b),width=a.shape[1],height=a.shape[0])
    if op=='result_layers':''')

# Normalize both directions to the same size for scale-enabled proposals.
replace('views.py','def _shape(im):','def _shape(im,allow_scale=False):')
replace('views.py','s=min(116/max(w,h),1.0); z=cv2.resize(m,None,fx=s,fy=s,interpolation=cv2.INTER_NEAREST);','s=116/max(w,h) if allow_scale else min(116/max(w,h),1.0); z=cv2.resize(m,(max(1,round(w*s)),max(1,round(h*s))),interpolation=cv2.INTER_NEAREST);')
replace('views.py','    return out,w,h','    return out,w,h,cv2.distanceTransform(1-out,cv2.DIST_L2,3)')
replace('views.py','    A,w,h=a; B,W,H=b','    A,w,h,da=a; B,W,H,db=b')
replace('views.py','    da=cv2.distanceTransform(1-A,cv2.DIST_L2,3); db=cv2.distanceTransform(1-B,cv2.DIST_L2,3)\n','')
replace('views.py','    B,w,h=b','    B,w,h,db=b')
replace('views.py','h if k%2 else w,w if k%2 else h),allow_scale)','h if k%2 else w,w if k%2 else h,np.rot90(db,k)),allow_scale)')
replace('views.py','_shape(crop(a,r))','_shape(crop(a,r),allow_scale)')
replace('views.py','_shape(crop(b,r))','_shape(crop(b,r),allow_scale)')

replace('src/App.svelte',",processFilter=$state('Wszystkie')","")
replace('src/App.svelte',"processFilter='Wszystkie';","")
replace('src/App.svelte',"""&&(processFilter==='Wszystkie'||(processFilter==='Do oceny'?!c.impact?.processes?.length:c.impact?.processes?.includes(processFilter)))""","")
p=Path('src/App.svelte')
s=p.read_text(encoding='utf-8')
import re
s,n=re.subn(r'  const processes=.*\n','',s);assert n==1
s,n=re.subn(r'<label class="comment-edit">Możliwy wpływ na produkcję.*?</label>','',s);assert n==1
s,n=re.subn(r'{#if c\.impact\?\.processes\?\.length}<small class="process-tag">.*?</small>{/if}','',s);assert n==1
p.write_text(s,encoding='utf-8')

replace('src/App.svelte',"  function reset(){",'''  function removeFile(i){
    docs[i]=null;clearAreas();tab='Porównanie';error='';
    status=`Usunięto rysunek ${i?'B':'A'}.`;
  }
  function reset(){''')
replace('src/App.svelte',"""<span>＋</span></button>{/each}""","""<span>＋</span></button>
      {#if d}<button class="remove-file" disabled={busy} onclick={()=>removeFile(i)}>Usuń plik {i?'B':'A'}</button>{/if}{/each}""")
replace('src/App.svelte',"""<button class="action centered" disabled={busy} onclick={reset}>＋ Nowe porównanie</button>""","")
replace('src/App.svelte',"""<div class="header-right">""","""<div class="header-right"><button disabled={busy||!docs.some(Boolean)} onclick={reset}>Nowe porównanie</button>""")
replace('src/App.svelte','function clearAreas(){pendingReview=null;','function clearAreas(){pendingReview=null;proposalsHandled=false;')
replace('src/App.svelte','let batchFilter=$state(\'\');','''let batchFilter=$state('');
  let proposalsHandled=$state(false), allViews=$state(null), allOpen=$state(false), allMode=$state('Nakładanie');
  let onlyChangedViews=$state(false);
  let viewResults=$derived(results.slice(1,pairs.length+1).map((r,i)=>({
    index:i+1,name:r.name,count:r.changes.length,changed:!!(r.added||r.removed)
  })));
  async function openViewResult(index){
    allOpen=false;
    await selectResult(index);
  }
  async function showAllViews(){
    await task('Przygotowywanie wszystkich rzutów…',async()=>{
      if(!allViews)allViews=await call('view_sheet');
      allMode='Nakładanie';onlyChangedViews=false;allOpen=true;status='Wyświetlono wszystkie wyrównane pary.';
    });
  }''')
replace('src/App.svelte','function invalidate(){detail=null;','function invalidate(){allViews=null;allOpen=false;detail=null;')
replace('src/App.svelte',"settings.autoViews&&!pairs.length","settings.autoViews&&!proposalsHandled&&!pairs.length")
replace('src/App.svelte',"function accept(){pairs=[...pairs,...proposals.map(p=>[p[0],p[1]])];proposals=[];selected=[null,null];invalidate();status=`Zatwierdzono pary: ${pairs.length}.`;}","""function accept(indices=proposals.map((_,i)=>i)){
    const added=indices.map(i=>proposals[i].slice(0,2));
    pairs=[...pairs,...added];proposals=proposals.filter((_,i)=>!indices.includes(i));
    proposalsHandled=true;selected=[null,null];viewFocus=null;invalidate();
    status=`Zatwierdzono pary: ${pairs.length}.`;
  }
  function rejectProposal(i){
    proposals=i===null?[]:proposals.filter((_,j)=>i!==j);
    proposalsHandled=true;viewFocus=null;
  }""")
replace('src/App.svelte',"""<div class="inline"><button disabled={busy} onclick={accept}>Zatwierdź</button><button disabled={busy} onclick={()=>{proposals=[];settings.autoViews=false;}}>Odrzuć</button></div>""","""<div class="inline"><button disabled={busy} onclick={()=>accept()}>Zatwierdź</button><button disabled={busy} onclick={()=>rejectProposal(null)}>Odrzuć wszystkie</button></div>
        {#each proposals as p,i}
          <div class="session-buttons">
            <button disabled={busy} onclick={()=>{viewFocus=p.slice(0,2);viewFocusKey++;}}>Para {i+1} · {Math.round(p[2]*100)}%</button>
            <button disabled={busy} onclick={()=>accept([i])}>Dodaj</button>
            <button disabled={busy} onclick={()=>rejectProposal(i)}>Odrzuć</button>
          </div>
        {/each}""")
replace('src/App.svelte','{#if viewPreview}\n  <dialog','''{#if allOpen}
  <dialog class="source-detail view-dialog" aria-label="Wszystkie wyrównane rzuty" use:openViewDialog onclose={()=>allOpen=false}>
    <div class="detail-toolbar">
      <b>Wszystkie wyrównane rzuty · {pairs.length}</b>
      <label>Widok <select bind:value={allMode}><option>Nakładanie</option><option>Obok siebie</option><option>Suwak</option></select></label>
      {#if allMode==='Nakładanie'}<label>Przezroczystość B <input type="range" min="0" max="100" bind:value={blend}/></label>{/if}
      <form method="dialog"><button>Zamknij · Esc</button></form>
    </div>
    <nav class="view-result-nav" aria-label="Wyniki poszczególnych rzutów">
      <label class="toggle"><input type="checkbox" bind:checked={onlyChangedViews}/> Tylko rzuty ze zmianami</label>
      {#each viewResults.filter(r=>!onlyChangedViews||r.changed) as r (r.index)}
        <button onclick={()=>openViewResult(r.index)}>{r.name} · {r.changed?`Pozycje: ${r.count}`:'Bez wykrytych różnic'}</button>
      {:else}
        <span>Brak rzutów ze zmianami.</span>
      {/each}
    </nav>
    <div class="view-preview"><CompareModes layers={allViews} mode={allMode} {blend} split={splitPos} onSplit={v=>splitPos=v} {axis}/></div>
  </dialog>
{/if}
{#if viewPreview}
  <dialog''')
replace('src/App.svelte','<div class="view-extra">','''<div class="view-extra">
        {#if pairs.length}<button disabled={busy} onclick={showAllViews}>Wszystkie wyrównane rzuty</button>{/if}''')
with Path('src/style.css').open('a',encoding='utf-8') as f:
    f.write("""
.app input[type=range]{accent-color:var(--accent);background:transparent;padding:0}
.app input[type=range]::-webkit-slider-runnable-track{height:5px;border-radius:4px;background:var(--line)}
.app input[type=range]::-webkit-slider-thumb{appearance:none;width:14px;height:14px;margin-top:-4px;border:0;border-radius:50%;background:var(--accent)}
.app input[type=range]{appearance:none;min-height:20px}
.app input[type=range]:focus-visible{outline:2px solid var(--accent);outline-offset:3px}
.remove-file{align-self:flex-end;font-size:12px}
.view-result-nav{display:flex;flex-wrap:wrap;align-items:center;gap:6px;max-height:24vh;overflow:auto;flex-shrink:0}
.sidebar:not(.result-side)>*{flex-shrink:0}
.sidebar:not(.result-side) .pair-list{max-height:180px}
""")

replace('bridge.py','            annotations.extend(bom);note+=\' \'+bomnote','''            annotations.extend(bom);note+=' '+bomnote
            annotations.extend(AD11.pdf_content_annotations(docs,[int(d.get('page',0)) for d in specs]))''')
replace('src/App.svelte','{Math.round(p.quality*100)}%</button>{/each}', '{p.basis||Math.round(p.quality*100)+\'%\'}</button>{/each}')
replace('bridge.py',"""        proposals,na,nb=views.propose(a,b,ignores[0]+[p[0] for p in pairs],ignores[1]+[p[1] for p in pairs],s['scale']);return dict(proposals=proposals[:40-len(pairs)],a=na,b=nb)""","""        excludes=[ignores[i]+[p[i] for p in pairs] for i in range(2)]
        named=[]
        if all(d.kind=='pdf' for d in docs):
            pages=[int(d.get('page',0)) for d in specs]
            markers=AD11.title_block_markers(docs,pages,imgs)
            for i,points in enumerate(markers):
                excludes[i].extend((x-1,y-1,x+1,y+1) for x,y in points)
            named=AD11.named_view_pairs(docs,pages,imgs,excludes,s['scale'])
        for i in range(2):
            excludes[i].extend(p[i] for p in named)
        proposals,na,nb=views.propose(a,b,*excludes,s['scale'])
        return dict(proposals=(named+proposals)[:40-len(pairs)],a=na+len(named),b=nb+len(named))""")
replace('src/App.svelte','>Para {i+1} · {Math.round(p[2]*100)}%</button>','>Para {i+1}{p[3]?\' · \'+p[3]:\'\'} · {Math.round(p[2]*100)}%</button>')

replace('bridge.py',"    if op=='match_pages':return S10.page_proposals(req['paths'],cache)",'''    if op=='preview_pages':
        specs=req['docs']
        if not isinstance(specs,list) or not 1<=len(specs)<=2:
            raise ValueError('Wybierz jedną lub dwie strony do podglądu.')
        previews=[]
        for spec in specs:
            if spec.get('fingerprint') and S10.fingerprint(spec['path'])!=spec['fingerprint']:
                raise ValueError('Plik źródłowy zmienił się. Wczytaj ponownie.')
            _,image=S10.cached_render(spec,45,cache)
            previews.append(dict(src=png(image),width=image.shape[1],height=image.shape[0]))
        return {'previews': previews}
    if op=='match_pages':return S10.page_proposals(req['paths'],cache)''')

replace('src/App.svelte','  async function matchPages(){', '''  let pageBrowser=$state(false), pageThumbs=$state({}), pageThumbErrors=$state({});
  let thumbQueue=Promise.resolve(), browserGeneration=0;
  let pageRows=$derived(pageSuggestions?[
    ...pageSuggestions.pairs.map(p=>({p,items:[{side:0,page:p.a},{side:1,page:p.b}]})),
    ...pageSuggestions.unmatchedA.map(page=>({p:null,items:[{side:0,page}]})),
    ...pageSuggestions.unmatchedB.map(page=>({p:null,items:[{side:1,page}]}))
  ]:[]);

  function closePageBrowser(){
    pageBrowser=false;
    browserGeneration++;
  }
  async function browsePages(){
    if(!pageSuggestions){
      await matchPages();
      if(!pageSuggestions)return;
    }
    pageBrowser=true;
  }
  function loadVisibleThumbnails(node,{row,index}){
    const generation=browserGeneration;
    const observer=new IntersectionObserver(entries=>{
      if(!entries.some(entry=>entry.isIntersecting))return;
      observer.disconnect();
      if(pageThumbs[index])return;
      pageThumbErrors[index]='';
      thumbQueue=thumbQueue.then(async()=>{
        if(generation!==browserGeneration||!pageBrowser)return;
        try{
          const request=row.items.map(({side,page})=>({
            path:docs[side].path,page,fingerprint:docs[side].fingerprint
          }));
          const result=await call('preview_pages',{docs:request});
          if(generation===browserGeneration)pageThumbs[index]=result.previews;
        }catch(e){
          if(generation===browserGeneration)pageThumbErrors[index]=String(e);
        }
      });
    },{root:node.closest('.page-browser-scroll'),rootMargin:'180px'});
    observer.observe(node);
    return {destroy:()=>observer.disconnect()};
  }
  async function choosePageRow(row){
    closePageBrowser();
    if(row.p){
      await openPair(row.p);
      return;
    }
    const {side,page}=row.items[0];
    const previous=pageSuggestions;
    await load(side,docs[side].path,page);
    pageSuggestions=previous;
  }
  async function matchPages(){''')
replace('src/App.svelte',"""pageSuggestions=await call('match_pages',{paths:docs.map(d=>d.path)});""","""const suggestions=await call('match_pages',{paths:docs.map(d=>d.path)});
    pageThumbs={};pageThumbErrors={};pageSuggestions=suggestions;""")
replace('src/App.svelte','pageSuggestions=null;pairs=[];', 'closePageBrowser();pageThumbs={};pageThumbErrors={};pageSuggestions=null;pairs=[];')
replace('src/App.svelte','onclick={matchPages}>⇄ <span>Dopasuj strony</span>', 'onclick={browsePages}>⇄ <span>Przeglądaj strony</span>')
replace('src/App.svelte','{#if allOpen}\n  <dialog','''{#if pageBrowser}
  <dialog class="source-detail view-dialog" aria-label="Przegląd stron" use:openViewDialog onclose={closePageBrowser}>
    <div class="detail-toolbar">
      <b>Przegląd stron · {pageSuggestions.pairs.length} par</b>
      <span>Bez pary: A {pageSuggestions.unmatchedA.length} · B {pageSuggestions.unmatchedB.length}</span>
      <form method="dialog"><button>Zamknij · Esc</button></form>
    </div>
    <div class="page-browser-scroll" tabindex="0" role="region" aria-label="Przewijane strony rysunków">
      {#each pageRows as row,index (index)}
        <section class="page-browser-row" use:loadVisibleThumbnails={{row,index}}>
          <div class="detail-toolbar">
            <b>{row.p?`A ${row.p.a+1} ↔ B ${row.p.b+1}`:`Bez pary · ${row.items[0].side?'B':'A'} ${row.items[0].page+1}`}</b>
            <span>{row.p?.basis||''}</span>
            <button disabled={busy} onclick={()=>choosePageRow(row)}>{row.p?'Otwórz parę do analizy':'Otwórz stronę'}</button>
          </div>
          {#if pageThumbErrors[index]}<p role="status">{pageThumbErrors[index]}</p>{/if}
          <div class="page-browser-images">
            {#each row.items as item,j}
              {@const preview=pageThumbs[index]?.[j]}
              <div class="page-browser-image">
                {#if preview}
                  <img src={preview.src} alt={`Rysunek ${item.side?'B':'A'}, strona ${item.page+1}`}
                       width={preview.width} height={preview.height}/>
                {:else if !pageThumbErrors[index]}
                  <span>Wczytywanie strony…</span>
                {/if}
              </div>
            {/each}
          </div>
        </section>
      {/each}
    </div>
  </dialog>
{/if}
{#if allOpen}
  <dialog''')
with Path('src/style.css').open('a',encoding='utf-8') as f:
    f.write("""
.page-browser-scroll{flex:1;min-height:0;overflow-y:scroll;scrollbar-gutter:stable;scrollbar-color:var(--muted) var(--surface);padding:4px 10px 12px 4px}
.page-browser-row{border:1px solid var(--line);border-radius:8px;margin-bottom:12px;padding:10px;min-height:min(65vh,620px)}
.page-browser-images{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin-top:8px}
.page-browser-image{min-height:200px;background:var(--canvas);display:grid;place-items:center}
.page-browser-image img{display:block;width:100%;height:auto;max-height:70vh;object-fit:contain}
""")

# Reuse segmentation for caption-driven and geometry-driven candidates.
replace('views.py','def propose(a,b,exclude_a=(),exclude_b=(),allow_scale=False):','def propose(a,b,exclude_a=(),exclude_b=(),allow_scale=False,regions=None):')
replace('views.py','    ra=[r for r in detect(a) if not any(overlap(r,q) for q in exclude_a)]; rb=[r for r in detect(b) if not any(overlap(r,q) for q in exclude_b)]','''    raw_a, raw_b = regions if regions is not None else (detect(a), detect(b))
    ra=[r for r in raw_a if not any(overlap(r,q) for q in exclude_a)]
    rb=[r for r in raw_b if not any(overlap(r,q) for q in exclude_b)]''')
replace('bridge.py','        named=[]\n        if all(d.kind', '        regions=[views.detect(im) for im in imgs]\n        named=[]\n        if all(d.kind')
replace('bridge.py',"named=AD11.named_view_pairs(docs,pages,imgs,excludes,s['scale'])","named=AD11.named_view_pairs(docs,pages,imgs,excludes,s['scale'],regions)")
replace('bridge.py',"proposals,na,nb=views.propose(a,b,*excludes,s['scale'])","proposals,na,nb=views.propose(a,b,*excludes,s['scale'],regions=regions)")
replace('bridge.py','def process(req,cache):','def process(req,cache,render_cache=None):')
replace('bridge.py',"S10.cached_render(d,s['dpi'],cache) for d in specs","S10.cached_render(d,s['dpi'],render_cache or cache) for d in specs")
replace('bridge.py',"""    if op=='preview_pages':""","""    if op=='compare_page':
        import tempfile
        requested=req.get('settings',{})
        quick=not bool(req.get('detailed'))
        options={**requested}
        if quick:
            options.update(dpi=min(int(requested.get('dpi',160)),110),vector=False,
                           ocr=False,symbolCheck=False,hatch=False,thinMm=0,scanHatch=False,
                           deskew=False,despeckle=False,gpuCheck=False)
        page_request={'docs':req['docs'],'settings':options}
        with tempfile.TemporaryDirectory(dir=cache) as work:
            scratch=Path(work)
            found=process({'op':'detect',**page_request},scratch,render_cache=cache)['proposals'] if options.get('autoViews',True) else []
            raster=process({'op':'compare',**page_request,'pairs':[p[:2] for p in found],
                            'scaledViews':[i for i,p in enumerate(found) if len(p)>4 and p[4]]},
                           scratch,render_cache=cache)
            from numpy import asarray
            with Image.open(scratch/'result_0.png') as im:
                im.thumbnail((1000,760))
                src=png(asarray(im))
            summary=[dict(name=result['name'],unit=result['unit'],count=len(result['changes']),
                          added=result['added'],removed=result['removed']) for result in raster['results']]
            previews=[]
            for i in range(len(found)):
                with Image.open(scratch/f'result_{i+1}.png') as im:
                    im.thumbnail((480,360))
                    previews.append(png(asarray(im)))
            return dict(results=summary,src=src,annotations=raster['annotations'],previews=previews,
                        names=[p[3] if len(p)>3 else '' for p in found],dpi=options.get('dpi',160))
    if op=='preview_pages':""")
replace('bridge.py',"""        result=E.compare(*crops,f'Rzut {i+1}',local=True,manual=view_transforms.get(i),**common)""","""        pair_options={**common,'allow_scale':s['scale'] or i in req.get('scaledViews',[])}
        result=E.compare(*crops,f'Rzut {i+1}',local=True,manual=view_transforms.get(i),**pair_options)""")

replace('bridge.py',"""    def compare_pair(i):""","""    scaled_views=req.get('scaledViews',[])
    if not isinstance(scaled_views,list) or any(type(i) is not int or not 0<=i<len(pairs) for i in scaled_views):
        raise ValueError('Nieprawidłowe ustawienia skali rzutów.')

    def compare_pair(i):""")
replace('bridge.py',"i in req.get('scaledViews',[])","i in scaled_views")
replace('bridge.py',"    data['identity']=I13.result_identity(data)","    if scaled_views:\n        data['meta']['scaledViews']=sorted(set(scaled_views))\n    data['identity']=I13.result_identity(data)")
replace('src/App.svelte','  let pageBrowser=$state(false),','''  let scaledViews=$state([]), documentResults=$state({}), documentBusy=$state(false), detailedPages=$state(false);
  async function compareDocument(){
    if(documentBusy||!pageSuggestions?.pairs.length)return;
    documentBusy=true;
    documentResults={};
    const settingsSnapshot=$state.snapshot(settings);
    const sources=docs.map(d=>({path:d.path,fingerprint:d.fingerprint}));
    try{
      const matches=$state.snapshot(pageSuggestions.pairs);
      for(const [index,pair] of matches.entries()){
        status=`Porównywanie pary ${index+1} z ${matches.length}…`;
        try{
          const specs=[{...sources[0],page:pair.a},{...sources[1],page:pair.b}];
          documentResults[index]=await call('compare_page',{docs:specs,settings:settingsSnapshot,detailed:detailedPages});
        }catch(e){
          documentResults[index]={error:String(e)};
        }
      }
      const failed=Object.values(documentResults).filter(row=>row.error).length;
      status=failed?`Ukończono ${matches.length-failed}/${matches.length} par. Sprawdź błędy przy arkuszach.`:`Porównano ${matches.length} par stron.`;
    }finally{
      documentBusy=false;
    }
  }
  let pageBrowser=$state(false),''')
replace('src/App.svelte','viewPoints:$state.snapshot(viewPoints)','viewPoints:$state.snapshot(viewPoints),scaledViews:$state.snapshot(scaledViews)')
replace('src/App.svelte','closePageBrowser();pageThumbs={};','closePageBrowser();scaledViews=[];documentResults={};pageThumbs={};')
replace('src/App.svelte','viewPoints=s.viewPoints||[];','viewPoints=s.viewPoints||[];scaledViews=s.scaledViews||[];')
replace('src/App.svelte','    pairs=[...pairs,...added];proposals=','    scaledViews=[...scaledViews,...indices.flatMap((i,j)=>proposals[i][4]?[pairs.length+j]:[])];\n    pairs=[...pairs,...added];proposals=')
replace('src/App.svelte','    viewPoints=viewPoints.filter((_,j)=>i!==j);','    viewPoints=viewPoints.filter((_,j)=>i!==j);\n    scaledViews=scaledViews.filter(j=>j!==i).map(j=>j>i?j-1:j);')
replace('src/App.svelte',' aria-label="Przegląd stron" use:openViewDialog onclose={closePageBrowser}', ' aria-label="Przegląd stron" use:openViewDialog oncancel={e=>{if(documentBusy)e.preventDefault();}} onclose={closePageBrowser}')
replace('src/App.svelte','''      <form method="dialog"><button>Zamknij · Esc</button></form>
    </div>
    <div class="page-browser-scroll"''','''      <label class="toggle"><input type="checkbox" bind:checked={detailedPages} disabled={documentBusy}/> Pełna analiza</label>
      <button class="primary" onclick={compareDocument} disabled={documentBusy||!pageSuggestions.pairs.length}>Porównaj wszystkie pary</button>
      <form method="dialog"><button disabled={documentBusy}>Zamknij · Esc</button></form>
    </div>
    {#if documentBusy||Object.keys(documentResults).length}<div role="status">{status}</div>{/if}
    <div class="page-browser-scroll"''')
replace('src/App.svelte','disabled={busy} onclick={()=>choosePageRow(row)}','disabled={busy||documentBusy} onclick={()=>choosePageRow(row)}')
replace('src/App.svelte','          {#if pageThumbErrors[index]}','''          {#if documentResults[index]?.error}
            <p role="status">{documentResults[index].error}</p>
          {:else if documentResults[index]}
            {@const report=documentResults[index]}
            <details class="metadata" open>
              <summary>Wynik · {report.dpi} DPI · Pary rzutów: {report.names.length}</summary>
              <img class="page-diff" src={report.src} alt="Różnice na arkuszu poza osobno porównanymi rzutami"/>
              {#each report.results as result,j}
                <p>{result.name}{j>0&&report.names[j-1]?' · '+report.names[j-1]:''}
                  · pozycje: {result.count} · +{result.added} / −{result.removed} ({result.unit})</p>
                {#if j>0&&report.previews[j-1]}
                  <details><summary>Pokaż różnice rzutu {j}</summary>
                    <img class="page-diff" loading="lazy" src={report.previews[j-1]} alt={'Różnice rzutu '+j}/>
                  </details>
                {/if}
              {/each}
              {#if report.annotations.length}
                <details><summary>Dane techniczne i zestawienie części</summary>
                  {#each report.annotations as row}<p><b>{row.field}</b> {row.old||'—'} → {row.new||'—'}</p>{/each}
                </details>
              {/if}
            </details>
          {/if}
          {#if pageThumbErrors[index]}''')
with Path('src/style.css').open('a',encoding='utf-8') as f:
    f.write('\n.page-diff{display:block;width:100%;max-height:70vh;object-fit:contain;background:var(--canvas)}\n')
replace('src/App.svelte',"""const previous=pageSuggestions;clearAreas();pageSuggestions=previous;status='Wczytano proponowaną parę.';""","""const previous=pageSuggestions,overview=documentResults,thumbs=pageThumbs;
    clearAreas();pageSuggestions=previous;documentResults=overview;pageThumbs=thumbs;
    status='Wczytano proponowaną parę.';""")
replace('src/App.svelte',"""    const previous=pageSuggestions;
    await load(side,docs[side].path,page);
    pageSuggestions=previous;""","""    const previous=pageSuggestions,overview=documentResults,thumbs=pageThumbs;
    await load(side,docs[side].path,page);
    pageSuggestions=previous;documentResults=overview;pageThumbs=thumbs;""")

replace('bridge.py','        named=[]\n        if all(d.kind','        named,unmatched=[], [[],[]]\n        if all(d.kind')
replace('bridge.py',"named=AD11.named_view_pairs(docs,pages,imgs,excludes,s['scale'],regions)","named,unmatched=AD11.named_view_pairs(docs,pages,imgs,excludes,s['scale'],regions)")
replace('bridge.py','a=na+len(named),b=nb+len(named))','a=na+len(named),b=nb+len(named),unmatchedViews=unmatched)')
replace('bridge.py',"""            found=process({'op':'detect',**page_request},scratch,render_cache=cache)['proposals'] if options.get('autoViews',True) else []""","""            detection=process({'op':'detect',**page_request},scratch,render_cache=cache) if options.get('autoViews',True) else {}
            proposals=detection.get('proposals',[])
            found=[p for p in proposals if len(p)<6 or not p[5]]
            review=[p[3] for p in proposals if len(p)>=6 and p[5]]""")
replace('bridge.py',"""names=[p[3] if len(p)>3 else '' for p in found],dpi=options.get('dpi',160))""","""names=[p[3] if len(p)>3 else '' for p in found],review=review,
                        unmatchedViews=detection.get('unmatchedViews',[[],[]]),dpi=options.get('dpi',160))""")
replace('src/App.svelte',"""function accept(indices=proposals.map((_,i)=>i)){""","""function accept(indices=proposals.flatMap((p,i)=>p[5]?[]:[i])){
    if(!indices.length)return;""")
replace('src/App.svelte',"""<button disabled={busy} onclick={()=>accept()}>Zatwierdź</button>""","""<button disabled={busy||!proposals.some(p=>!p[5])} onclick={()=>accept()}>Zatwierdź</button>""")
replace('src/App.svelte',""" · {Math.round(p[2]*100)}%</button>""",""" · {p[5]?'Do sprawdzenia':Math.round(p[2]*100)+'%'}</button>""")
replace('src/App.svelte',"""              {#if report.annotations.length}""","""              {#if report.review.length}<p>Propozycje do sprawdzenia: {report.review.join(', ')}.</p>{/if}
              {#if report.unmatchedViews.some(labels=>labels.length)}
                <p>Podpisy bez pary · A: {report.unmatchedViews[0].join(', ')||'—'} · B: {report.unmatchedViews[1].join(', ')||'—'}.</p>
              {/if}
              {#if report.annotations.length}""")

replace('bridge.py',"""    if op=='compare_page':""","""    if op=='revision_excerpt':
        fragments=R12.revision_excerpt(req['docs'],req['rects'])
        return {'images':['data:image/png;base64,'+base64.b64encode(x).decode('ascii') for x in fragments]}
    if op=='revision_pdf':
        return {'path':str(R12.revision_pdf(req['folder'],req['entries']))}
    if op=='compare_page':""")
replace('bridge.py',"names=[p[3] if len(p)>3 else '' for p in found],review=review,","names=[p[3] if len(p)>3 else '' for p in found],review=review,\n                        located=raster.get('located',[]),")
replace('bridge.py',"""    if view_transforms:
        data['meta']['viewPoints']=view_points""","""    if req.get('locateChanges') and all(d.kind=='pdf' for d in docs):
        data['located']=R12.located_pdf_changes(docs,[int(d.get('page',0)) for d in specs],imgs,raster,pairs,ignores)
    if view_transforms:
        data['meta']['viewPoints']=view_points""")
replace('bridge.py',"""'scaledViews':[i for i,p in enumerate(found) if len(p)>4 and p[4]]},""","""'scaledViews':[i for i,p in enumerate(found) if len(p)>4 and p[4]],'locateChanges':True},""")
replace('bridge.py',"""    if op=='match_pages':return S10.page_proposals(req['paths'],cache)""","""    if op=='match_pages':
        found=S10.page_proposals(req['paths'],cache)
        if all(Path(path).suffix.lower()=='.pdf' for path in req['paths']):
            found['movedViews']=AD11.moved_view_candidates(req['paths'],found['pairs'])
        return found""")
replace('bridge.py',"""        with tempfile.TemporaryDirectory(dir=cache) as work:
            scratch=Path(work)
            detection=process""","""        saved=req.get('viewSetup')
        if saved:
            options['dpi']=int(requested.get('dpi',160))
        with tempfile.TemporaryDirectory(dir=cache) as work:
            scratch=Path(work)
            detection=process""")
replace('bridge.py',"""if options.get('autoViews',True) else {}""","""if not saved and options.get('autoViews',True) else {}""")
replace('bridge.py',"""            review=[p[3] for p in proposals if len(p)>=6 and p[5]]
            raster=process({'op':'compare',**page_request,'pairs':[p[:2] for p in found],
                            'scaledViews':[i for i,p in enumerate(found) if len(p)>4 and p[4]],'locateChanges':True},
                           scratch,render_cache=cache)""","""            review=[p[3] for p in proposals if len(p)>=6 and p[5]]
            setup=saved or {'pairs':[p[:2] for p in found],
                            'scaledViews':[i for i,p in enumerate(found) if len(p)>4 and p[4]]}
            raster=process({'op':'compare',**page_request,**setup,'locateChanges':True},
                           scratch,render_cache=cache)""")
replace('bridge.py',"""            for i in range(len(found)):
                with Image.open(scratch/f'result_{i+1}.png') as im:""","""            for i in range(len(setup['pairs'])):
                with Image.open(scratch/f'result_{i+1}.png') as im:""")
replace('bridge.py',"""names=[p[3] if len(p)>3 else '' for p in found],review=review,""","""names=['']*len(setup['pairs']) if saved else [p[3] if len(p)>3 else '' for p in found],review=review,""")
replace('src/App.svelte','  async function compareDocument(){','''  let sheetSetups=$state({}), revisionFocus=$state(null), revisionLoading=$state(false);
  let importantOnly=$state(false), reportSelection=$state({});
  const sheetKey=(a,b)=>a+':'+b;
  function geometrySetup(){
    const s=spec();
    return {pairs:s.pairs,ignores:s.ignores,anchors:s.anchors,viewPoints:s.viewPoints,scaledViews:s.scaledViews,sizes:s.sizes};
  }
  function rememberSheet(){
    if(!ready||pointMode||viewTarget!==null||docs.some(d=>d.dpi!==settings.dpi))return;
    const key=sheetKey(docs[0].page,docs[1].page);
    const setup=geometrySetup();
    if(setup.pairs.length||setup.anchors.length||setup.ignores.some(r=>r.length)){
      sheetSetups[key]=setup;
    }else{
      delete sheetSetups[key];
    }
  }
  function restoreSheet(a,b){
    const s=sheetSetups[sheetKey(a,b)];
    if(!s||s.sizes.some(([w,h],i)=>docs[i].width!==w||docs[i].height!==h))return;
    pairs=s.pairs;ignores=s.ignores;anchors=s.anchors.length?s.anchors:[[],[]];
    viewPoints=s.viewPoints;scaledViews=s.scaledViews;
  }
  function revisionEntry(a,b,row){
    return {docs:[{path:docs[0].path,page:a,fingerprint:docs[0].fingerprint},
                  {path:docs[1].path,page:b,fingerprint:docs[1].fingerprint}],
            rects:row.rects,description:`${row.category} · ${row.old||'—'} → ${row.new||'—'}`};
  }
  async function showRevisionDetail(a,b,row){
    if(revisionLoading||documentBusy)return;
    const entry=revisionEntry(a,b,row);
    const key=JSON.stringify(entry);
    revisionLoading=true;error='';
    try{
      const data=await call('revision_excerpt',entry);
      revisionFocus={...entry,...data,key};
    }catch(e){error=String(e);}
    finally{revisionLoading=false;}
  }
  async function exportRevisionPdf(){
    const entries=Object.values($state.snapshot(reportSelection));
    if(!entries.length)return;
    try{
      const folder=await open({directory:true,multiple:false});
      if(!folder)return;
      const result=await call('revision_pdf',{folder,entries});
      status='Zapisano '+result.path;
    }catch(e){error=String(e);}
  }
  function bomGroups(annotations){
    const groups=new Map();
    for(const row of annotations){
      for(const field of row.fields||[]){
        const key=JSON.stringify(field);
        if(!groups.has(key))groups.set(key,{...field,parts:[]});
        groups.get(key).parts.push(row.field);
      }
    }
    return [...groups.values()];
  }
  async function compareDocument(){''')
replace('src/App.svelte',"""    documentBusy=true;
    documentResults={};""","""    rememberSheet();documentBusy=true;
    documentResults={};reportSelection={};""")
replace('src/App.svelte',"""documentResults[index]=await call('compare_page',{docs:specs,settings:settingsSnapshot,detailed:detailedPages});""","""const viewSetup=sheetSetups[sheetKey(pair.a,pair.b)];
          documentResults[index]=await call('compare_page',{docs:specs,settings:settingsSnapshot,detailed:detailedPages,
                                                            viewSetup:viewSetup?$state.snapshot(viewSetup):null});""")
replace('src/App.svelte',"""closePageBrowser();scaledViews=[];documentResults={};""","""closePageBrowser();scaledViews=[];documentResults={};sheetSetups={};reportSelection={};revisionFocus=null;""")
replace('src/App.svelte',"""const previous=pageSuggestions,overview=documentResults,thumbs=pageThumbs;
    clearAreas();pageSuggestions=previous;documentResults=overview;pageThumbs=thumbs;""","""const previous=pageSuggestions,overview=documentResults,thumbs=pageThumbs,setups=sheetSetups,selection=reportSelection;
    clearAreas();pageSuggestions=previous;documentResults=overview;pageThumbs=thumbs;
    sheetSetups=setups;reportSelection=selection;restoreSheet(p.a,p.b);""")
# Capture the old page before assigning the new docs inside the existing openPair flow.
replace('src/App.svelte',"""async function openPair(p){await task('Wczytywanie pary stron…',async()=>{docs=""","""async function openPair(p){rememberSheet();await task('Wczytywanie pary stron…',async()=>{docs=""")
replace('src/App.svelte',"""spec:spec(),review:identity?""","""spec:{...spec(),sheetSetups:$state.snapshot(sheetSetups)},review:identity?""")
replace('src/App.svelte',"""scaledViews=s.scaledViews||[];""","""scaledViews=s.scaledViews||[];sheetSetups=s.sheetSetups||{};""")
replace('src/App.svelte',"""<button class="primary" onclick={compareDocument} disabled={documentBusy||!pageSuggestions.pairs.length}>Porównaj wszystkie pary</button>""","""<button class="primary" onclick={compareDocument} disabled={documentBusy||!pageSuggestions.pairs.length}>Porównaj wszystkie pary</button>
      {#if Object.keys(reportSelection).length}
        <button disabled={documentBusy} onclick={exportRevisionPdf}>Eksport PDF · {Object.keys(reportSelection).length}</button>
      {/if}""")
replace('src/App.svelte',"""    <div class="page-browser-scroll" tabindex="0" role="region" aria-label="Przewijane strony rysunków">
      {#each pageRows as row,index (index)}""","""    {#if error}<p role="alert">{error}</p>{/if}
    <div class="page-browser-scroll" tabindex="0" role="region" aria-label="Przewijane strony rysunków">
      {#if Object.keys(documentResults).length}
        <nav class="revision-overview" aria-label="Podsumowanie rewizji">
          <strong>Podsumowanie rewizji</strong>
          <label><input type="checkbox" bind:checked={importantOnly}/> Zmiany do sprawdzenia</label>
          {#each pageRows as row,index (index)}
            {@const report=documentResults[index]}
            {#if report&&!report.error}
              <button onclick={()=>document.getElementById('revision-page-'+index)?.scrollIntoView({block:'start'})}>
                Arkusz A {row.p.a+1} / B {row.p.b+1} · Wymiary: {report.located.filter(x=>x.category==='Możliwy wymiar').length}
                · Oznaczenia spoin: {report.located.filter(x=>x.category==='Oznaczenie spoiny').length}
                · BOM: {report.annotations.filter(x=>x.fields).length}
              </button>
              {#each report.located.filter(x=>x.category==='Możliwy wymiar').slice(0,4) as change}
                <button disabled={revisionLoading||documentBusy} onclick={()=>showRevisionDetail(row.p.a,row.p.b,change)}>
                  A {row.p.a+1} · {change.old} → {change.new}
                </button>
              {/each}
            {/if}
          {/each}
        </nav>
      {/if}
      {#if pageSuggestions.movedViews?.length}
        <details class="metadata"><summary>Możliwe detale przeniesione między arkuszami</summary>
          {#each pageSuggestions.movedViews as row}
            <button disabled={revisionLoading||documentBusy} onclick={()=>showRevisionDetail(row.a,row.b,{...row,category:'Porównanie podpisów widoków'})}>
              {row.old} · arkusz A {row.a+1} → {row.new} · arkusz B {row.b+1}
            </button>
          {/each}
        </details>
      {/if}
      {#each pageRows as row,index (index)}""")
replace('src/App.svelte',"""<section class="page-browser-row" use:loadVisibleThumbnails={{row,index}}>""","""<section class="page-browser-row" id={'revision-page-'+index} use:loadVisibleThumbnails={{row,index}}>""")
replace('src/App.svelte',"""              <img class="page-diff" src={report.src} alt="Różnice na arkuszu poza osobno porównanymi rzutami"/>""","""              {#if report.located.length}
                <div class="technical-list">
                  {#each report.located as change}
                    <button disabled={revisionLoading||documentBusy} onclick={()=>showRevisionDetail(row.p.a,row.p.b,change)}>
                      {change.category} · {change.old||'—'} → {change.new||'—'}
                    </button>
                  {/each}
                </div>
              {/if}
              {#if !importantOnly}
                <img class="page-diff" src={report.src} alt="Różnice na arkuszu poza osobno porównanymi rzutami"/>
              {/if}""")
replace('src/App.svelte',"""                  {#each report.annotations as row}<p><b>{row.field}</b> {row.old||'—'} → {row.new||'—'}</p>{/each}""","""                  {#each bomGroups(report.annotations) as field}
                    <details>
                      <summary>{field.name} · {field.old||'—'} → {field.new||'—'} · {field.parts.length} pozycji</summary>
                      <p>{field.parts.join(', ')}</p>
                    </details>
                  {/each}
                  {#each report.annotations.filter(row=>!row.fields) as row}
                    {#if !importantOnly||!row.field.includes('tabliczce')}
                      <p><b>{row.field}</b> {row.old||'—'} → {row.new||'—'}</p>
                    {/if}
                  {/each}""")
replace('src/App.svelte','{#if pageBrowser}\n  <dialog','''{#if revisionFocus}
  <dialog class="source-detail view-dialog" aria-label="Fragmenty zmiany" use:openViewDialog onclose={()=>revisionFocus=null}>
    <div class="detail-toolbar">
      <b>{revisionFocus.description}</b>
      <button onclick={()=>{
        const {key,images,...entry}=revisionFocus;
        if(reportSelection[key])delete reportSelection[key];else reportSelection[key]=entry;
      }}>{reportSelection[revisionFocus.key]?'Usuń z raportu PDF':'Dodaj do raportu PDF'}</button>
      <form method="dialog"><button>Zamknij · Esc</button></form>
    </div>
    {#if revisionFocus.rects.some(r=>!r)}<p>Po stronie bez oznaczenia pokazano okolicę tej samej pozycji arkusza.</p>{/if}
    <div class="detail-panes">
      {#each revisionFocus.images as src,j}<figure class="detail-side">
        <figcaption>{j?'B · Nowa rewizja':'A · Stara rewizja'}</figcaption>
        <div class="detail-scroll"><img {src} alt={j?'Fragment nowej rewizji':'Fragment starej rewizji'}/></div>
      </figure>{/each}
    </div>
  </dialog>
{/if}
{#if pageBrowser}
  <dialog''')
with Path('src/style.css').open('a',encoding='utf-8') as f:
    f.write('\n.revision-overview,.technical-list{display:flex;align-items:center;gap:6px;flex-wrap:wrap;margin:8px 0}.revision-overview{padding:10px;border:1px solid var(--line);border-radius:8px}.detail-side figure,.detail-panes figure{margin:0}\n')

replace('bridge.py',"""            previews=[]
            for i in range(len(setup['pairs'])):
                with Image.open(scratch/f'result_{i+1}.png') as im:
                    im.thumbnail((480,360))
                    previews.append(png(asarray(im)))""","""            previews,geometry=[],[]
            for i in range(len(setup['pairs'])):
                with Image.open(scratch/f'result_{i+1}.png') as im:
                    im.thumbnail((680,510))
                    hint=R12.removed_diagonals(asarray(im))
                    geometry.append('Znikające, zbiegające się przekątne' if hint>=4 else '')
                    previews.append(png(asarray(im)))""")
replace('bridge.py',"""annotations=raster['annotations'],previews=previews,""","""annotations=raster['annotations'],previews=previews,geometry=geometry,""")
replace('src/App.svelte',"""<details><summary>Pokaż różnice rzutu {j}</summary>""","""<details><summary>{report.geometry[j-1]||`Pokaż różnice rzutu ${j}`}</summary>""")

replace('src/App.svelte',"""  async function run(){if(viewTarget""","""  let alignmentOpen=$state(false);
  let multiPagePdf=$derived(docs.every(d=>d?.kind==='pdf')&&docs.some(d=>d.pages.length>1));
  async function runPrimary(){
    if(!ready||busy||documentBusy)return;
    if(multiPagePdf){
      await browsePages();
      if(pageBrowser&&pageSuggestions.pairs.length)await compareDocument();
    }else{
      await run(true);
    }
  }
  async function run(automatic=false){if(!ready||busy)return;if(viewTarget""")
replace('src/App.svelte',"""if(v.proposals.length){proposals=v.proposals;status='Sprawdź wykryte pary, zatwierdź i ponownie kliknij Porównaj.';return;}""","""if(v.proposals.length){proposals=v.proposals;if(automatic){accept();}else{alignmentOpen=true;status='Sprawdź wykryte pary, zatwierdź i ponownie kliknij Porównaj.';return;}}""")
replace('src/App.svelte',"""function globalKey(e){""","""function globalKey(e){
    if((e.ctrlKey||e.metaKey)&&e.key==='Enter'&&tab==='Porównanie'&&!e.repeat&&!document.querySelector('dialog[open]')){
      e.preventDefault();runPrimary();return;
    }""")
replace('src/App.svelte',"""pendingReview=null;proposalsHandled=false;anchors=""","""pendingReview=null;alignmentOpen=false;proposalsHandled=false;anchors=""")
replace('src/App.svelte',"""  function setSelect(i,r){""","""  function setSelect(i,r){if(r)alignmentOpen=true;""")
replace('src/App.svelte',"""<div class="section-label">01 / PLIKI ŹRÓDŁOWE</div>""","""<h2 class="comparison-sidebar-title">Pliki źródłowe</h2>""")
replace('src/App.svelte',"""{#each docs as d,i}<button class="file-card" ""","""{#each docs as d,i}<div class="comparison-file"><button class="file-card" """)
replace('src/App.svelte',"""<button class="remove-file" disabled={busy} onclick={()=>removeFile(i)}>Usuń plik {i?'B':'A'}</button>{/if}{/each}""","""<button class="remove-file" disabled={busy} aria-label={`Usuń plik ${i?'B':'A'}`} title={`Usuń plik ${i?'B':'A'}`} onclick={()=>removeFile(i)}>×</button>{/if}</div>{/each}
      <div class="comparison-primary">
        <button class="primary" disabled={!ready||busy||viewTarget!==null||pointMode} onclick={runPrimary}
                title="Ctrl+Enter">{multiPagePdf?'Porównaj cały PDF':'Porównaj rewizje'}</button>
      </div>""")
replace('src/App.svelte',"""      <div class="session-buttons"><button disabled={!ready||busy} onclick={saveSession} title="Zapisz ustawienia, pliki i pary">Zapisz sesję</button><button disabled={busy} onclick={restoreSession}>Otwórz</button></div>""","""      <details class="comparison-tools">
        <summary>Sesja</summary>
        <div class="session-buttons"><button disabled={!ready||busy} onclick={saveSession}>Zapisz sesję</button><button disabled={busy} onclick={restoreSession}>Otwórz sesję</button></div>
      </details>""")
replace('src/App.svelte',"""      {#if pageSuggestions}<div class="proposal"><b>Propozycje stron: {pageSuggestions.pairs.length}</b><div class="page-pairs">{#each pageSuggestions.pairs as p}<button disabled={busy} onclick={()=>openPair(p)}>A {p.a+1} → B {p.b+1} · {p.basis||Math.round(p.quality*100)+'%'}</button>{/each}</div><small>Bez pary: A {pageSuggestions.unmatchedA.length} · B {pageSuggestions.unmatchedB.length}</small></div>{/if}
      <div class="section-label">02 / WYRÓWNANIE RZUTÓW</div>""","""      <details class="comparison-tools" bind:open={alignmentOpen}>
        <summary>Rzuty i wyrównanie{pairs.length?` · ${pairs.length} par`:''}</summary>
        <div class="comparison-tools-body">""")
replace('src/App.svelte',"""      <div class="bottom-actions"><button class="primary" disabled={!ready||busy||proposals.length>0||viewTarget!==null} onclick={run}>▶ &nbsp; Porównaj rewizje</button></div>""","""        <button disabled={!ready||busy||proposals.length>0||viewTarget!==null} onclick={()=>run()}>
          Porównaj wybraną parę
        </button>
        </div>
      </details>""")
replace('src/App.svelte',"""<span class="offline"><i></i> OFFLINE</span><span class="version">0.16 beta</span>""","")
replace('src/App.svelte',"""<h1>Rysunki źródłowe</h1><p>Zaznacz rzuty lub wykryj je automatycznie. Suwak i nakładanie są w Wynikach.</p>""","""<h1>Rysunki źródłowe</h1>""")
replace('src/App.svelte',"""          <div class="page-browser-images">
            {#each row.items""","""          <details class="page-source-previews" open={!documentResults[index]}>
            <summary>Podgląd źródeł</summary>
          <div class="page-browser-images">
            {#each row.items""")
replace('src/App.svelte',"""          </div>
        </section>
      {/each}
    </div>
  </dialog>
{/if}
{#if allOpen}""","""          </div>
          </details>
        </section>
      {/each}
    </div>
  </dialog>
{/if}
{#if allOpen}""")
with Path('src/style.css').open('a',encoding='utf-8') as f:
    f.write("""
.comparison-sidebar-title{margin:0 0 6px;font-size:15px}
.comparison-file{display:flex;align-items:stretch;gap:4px}
.comparison-file .file-card{flex:1;min-width:0}
.comparison-file .remove-file{align-self:stretch;flex:0 0 30px;padding:0;font-size:17px}
.comparison-primary{margin:5px 0 8px}
.comparison-primary button{width:100%;min-height:42px}
.comparison-tools{padding:9px 10px;border:1px solid var(--line);border-radius:8px}
.comparison-tools summary,.page-source-previews summary{cursor:pointer;font-weight:600}
.comparison-tools-body{display:flex;flex-direction:column;gap:6px;padding-top:8px}
.comparison-tools>.session-buttons{padding-top:8px}
.page-source-previews{margin-top:12px}
""")
replace('src/App.svelte',"""<svelte:window onkeydown={globalKey}/>
{#if revisionFocus}""","""<svelte:window onkeydown={globalKey}/>
<div class:light class="app">
{#if revisionFocus}""")
replace('src/App.svelte',"""<div class:light class="app">
  <header>""","""  <header>""")
replace('src/App.svelte',"""onclick={()=>tab=t}>{t}{#if t==='Wyniki'&&results.length}<span class="count">{results.length}</span>{/if}""","""onclick={()=>{if(t==='Wyniki'&&!results.length&&Object.keys(documentResults).length)browsePages();else tab=t;}}>{t}{#if t==='Wyniki'&&(results.length||Object.keys(documentResults).length)}<span class="count">{results.length||Object.keys(documentResults).length}</span>{/if}""")
replace('src/App.svelte',"""onclick={browsePages}>⇄ <span>Przeglądaj strony</span>""","""onclick={browsePages}><span>{Object.keys(documentResults).length?'Wyniki wszystkich stron':'Przeglądaj strony'}</span>""")

replace('src/App.svelte',"""  async function drop(paths){if(busy||!paths.length)return;await task('Wczytywanie rysunków…',async()=>{let next=[...docs];if(paths.length>=2){next[0]=await loadOne(0,paths[0]);next[1]=await loadOne(1,paths[1]);}else{let i=!next[0]?0:1;next[i]=await loadOne(i,paths[0]);}docs=next;clearAreas();tab='Porównanie';status='Wczytano rysunki z przeciągnięcia.';});}""","""  function orderedRevisions(paths){
    const labels=paths.map(path=>path.split(/[\\\\/]/).at(-1).toLowerCase().split(/[^\\p{L}]+/u));
    const older=labels.map(words=>words.some(w=>['stary','stara','old','before'].includes(w)));
    const newer=labels.map(words=>words.some(w=>['nowy','nowa','new','after'].includes(w)));
    return older[1]&&!older[0]&&newer[0]&&!newer[1]?[paths[1],paths[0]]:paths;
  }
  async function drop(paths,fromDrop=false){
    if(busy||documentBusy||revisionLoading||!paths.length)return;
    let loaded=false;
    await task('Wczytywanie rysunków…',async()=>{
      const next=[...docs];
      if(paths.length>=2){
        const [first,second]=fromDrop?orderedRevisions(paths.slice(0,2)):paths;
        next[0]=await loadOne(0,first);
        next[1]=await loadOne(1,second);
      }else{
        const i=next[0]?1:0;
        next[i]=await loadOne(i,paths[0]);
      }
      docs=next;clearAreas();tab='Porównanie';status='Wczytano pliki.';loaded=true;
    });
    if(loaded&&fromDrop&&paths.length===2)await runPrimary();
  }
  async function swapRevisions(recompare=false){
    if(!ready||busy||documentBusy||revisionLoading)return;
    docs=[docs[1],docs[0]];
    clearAreas();tab='Porównanie';error='';status='Zamieniono starą i nową rewizję.';
    if(recompare)await runPrimary();
  }""")
replace('src/App.svelte',"if(e.payload.type==='drop')drop(e.payload.paths)","if(e.payload.type==='drop')drop(e.payload.paths,true)")
replace('src/App.svelte',"""  let importantOnly=$state(false), reportSelection=$state({});""","""  let importantOnly=$state(false), reportSelection=$state({});
  // Remove only the previous version's automatic bookmark.
  try{localStorage.removeItem('ds-last-revision-review-v1');}catch{}
  let reviewTarget=$state(null), reviewIndex=$state(-1);
  let guidedChanges=$derived.by(()=>{
    if(!pageSuggestions)return [];
    const queue=[];
    for(const [index,pair] of pageSuggestions.pairs.entries()){
      const result=documentResults[index];
      if(!result||result.error)continue;
      for(const row of result.located){
        const priority=row.category==='Możliwy wymiar'?0:row.category==='Oznaczenie spoiny'?3:2;
        queue.push({a:pair.a,b:pair.b,row,priority,id:JSON.stringify([pair.a,pair.b,row])});
      }
      for(const [i,hint] of result.geometry.entries()){
        if(!hint)continue;
        queue.push({a:pair.a,b:pair.b,priority:1,
                    id:JSON.stringify([pair.a,pair.b,i,hint]),
                    geometry:result.previews[i],description:`${result.names[i]||'Rzut '+(i+1)} · ${hint}`});
      }
    }
    return queue.sort((a,b)=>a.priority-b.priority||a.a-b.a);
  });
  function closeRevisionDetail(){
    revisionFocus=null;
    reviewIndex=-1;
  }
  async function openGuidedChange(index){
    const item=guidedChanges[index];
    if(!item||documentBusy||revisionLoading)return;
    if(item.geometry){
      revisionFocus={images:[item.geometry],description:item.description,
                     docs:[{page:item.a},{page:item.b}],geometry:true};
    }else{
      const opened=await showRevisionDetail(item.a,item.b,item.row);
      if(!opened)return;
    }
    reviewIndex=index;
    reviewTarget=item.id;
  }
  let resumeIndex=$derived(guidedChanges.findIndex(item=>item.id===reviewTarget));""")
replace('src/App.svelte',"""      revisionFocus={...entry,...data,key};
    }catch(e){error=String(e);}
    finally{revisionLoading=false;}""","""      revisionFocus={...entry,...data,key};
      return true;
    }catch(e){error=String(e);return false;}
    finally{revisionLoading=false;}""")
replace('src/App.svelte',"""  function globalKey(e){
    if((e.ctrlKey""","""  function globalKey(e){
    if(revisionFocus&&reviewIndex>=0&&['ArrowLeft','ArrowRight'].includes(e.key)
        &&!e.target?.matches?.('input,textarea,select,[contenteditable]')){
      e.preventDefault();
      openGuidedChange(reviewIndex+(e.key==='ArrowRight'?1:-1));return;
    }
    if((e.ctrlKey""")
replace('src/App.svelte',"""closePageBrowser();scaledViews=[];documentResults={};sheetSetups={};reportSelection={};revisionFocus=null;""","""closePageBrowser();scaledViews=[];documentResults={};sheetSetups={};reportSelection={};closeRevisionDetail();""")
replace('src/App.svelte',"""aria-label="Fragmenty zmiany" use:openViewDialog onclose={()=>revisionFocus=null}""","""aria-label="Fragmenty zmiany" use:openViewDialog oncancel={e=>{if(revisionLoading)e.preventDefault();}} onclose={closeRevisionDetail}""")
replace('src/App.svelte',"""      <b>{revisionFocus.description}</b>
      <button onclick={()=>{""","""      <b>{revisionFocus.description}</b>
      <span>A {revisionFocus.docs[0].page+1} / B {revisionFocus.docs[1].page+1}</span>
      {#if reviewIndex>=0}
        <button disabled={revisionLoading||reviewIndex===0} onclick={()=>openGuidedChange(reviewIndex-1)}>‹ Poprzednia</button>
        <span class="guided-count" aria-live="polite">{reviewIndex+1} / {guidedChanges.length}</span>
        <button disabled={revisionLoading||reviewIndex===guidedChanges.length-1} onclick={()=>openGuidedChange(reviewIndex+1)}>Następna ›</button>
      {/if}
      {#if !revisionFocus.geometry}<button onclick={()=>{""")
replace('src/App.svelte',"""      }}>{reportSelection[revisionFocus.key]?'Usuń z raportu PDF':'Dodaj do raportu PDF'}</button>
      <form method="dialog"><button>Zamknij · Esc</button></form>
    </div>
    {#if revisionFocus.rects.some""","""      }}>{reportSelection[revisionFocus.key]?'Usuń z raportu PDF':'Dodaj do raportu PDF'}</button>{/if}
      <form method="dialog"><button disabled={revisionLoading}>Zamknij · Esc</button></form>
    </div>
    {#if revisionFocus.geometry}
      <img class="guided-geometry" src={revisionFocus.images[0]} alt="Różnice całego rzutu"/>
    {:else}
    {#if revisionFocus.rects.some""")
replace('src/App.svelte',"""      </figure>{/each}
    </div>
  </dialog>
{/if}
{#if pageBrowser}""","""      </figure>{/each}
    </div>
    {/if}
  </dialog>
{/if}
{#if pageBrowser}""")
replace('src/App.svelte',"""      <b>Przegląd stron · {pageSuggestions.pairs.length} par</b>""","""      <b>Przegląd stron · {pageSuggestions.pairs.length} par</b>
      <button disabled={documentBusy||revisionLoading} onclick={()=>swapRevisions(true)}>Zamień A/B</button>
      {#if guidedChanges.length}<button class="primary" disabled={documentBusy||revisionLoading} onclick={()=>openGuidedChange(Math.max(0,resumeIndex))}>{resumeIndex>=0?'Kontynuuj przegląd':'Zacznij przegląd'}</button>{/if}""")
replace('src/App.svelte',"""    {#if documentBusy||Object.keys(documentResults).length}<div role="status">{status}</div>{/if}""","""    <div class="revision-source-labels"><span>A · {docs[0]?.name}</span><span>B · {docs[1]?.name}</span></div>
    {#if documentBusy||Object.keys(documentResults).length}<div role="status">{status}</div>{/if}""")
replace('src/App.svelte',"""title="Ctrl+Enter">{multiPagePdf?'Porównaj cały PDF':'Porównaj rewizje'}</button>
      </div>""","""title="Ctrl+Enter">{multiPagePdf?'Porównaj cały PDF':'Porównaj rewizje'}</button>
        {#if ready}<button class="swap-revisions" disabled={busy||pointMode||viewTarget!==null} onclick={()=>swapRevisions()}>Zamień A/B</button>{/if}
      </div>""")
with Path('src/style.css').open('a',encoding='utf-8') as f:
    f.write("""
.comparison-primary .swap-revisions{margin-top:5px;min-height:32px}
.guided-geometry{width:100%;min-height:0;flex:1;object-fit:contain}
.detail-toolbar .guided-count{margin-right:0;font-variant-numeric:tabular-nums}
.revision-source-labels{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;font-size:12px;color:var(--muted)}
.revision-source-labels span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
""")

replace('src/App.svelte','reportSelection={};closeRevisionDetail();','reportSelection={};reviewTarget=null;closeRevisionDetail();')
replace('src/App.svelte',"""    if(multiPagePdf){
      await browsePages();""","""    if(multiPagePdf){
      await browsePages(true);""")
replace('src/App.svelte','  async function browsePages(){','''  let browseReportsFirst=$state(false);
  async function browsePages(automatic=false){''')
replace('src/App.svelte',"""    pageBrowser=true;
  }
  function loadVisibleThumbnails""","""    browseReportsFirst=automatic===true||Object.keys(documentResults).length>0;
    pageBrowser=true;
  }
  function loadVisibleThumbnails""")
replace('src/App.svelte',"""if(generation!==browserGeneration||!pageBrowser)return;""","""if(generation!==browserGeneration||!pageBrowser||documentBusy)return;""")
replace('src/App.svelte',"""<section class="page-browser-row" id={'revision-page-'+index} use:loadVisibleThumbnails={{row,index}}>""","""<section class="page-browser-row" id={'revision-page-'+index}>""")
replace('src/App.svelte',"""          <details class="page-source-previews" open={!documentResults[index]}>
            <summary>Podgląd źródeł</summary>
          <div class="page-browser-images">""","""          {#if !documentBusy}
          <details class="page-source-previews" open={!browseReportsFirst&&!documentResults[index]}>
            <summary>Podgląd źródeł</summary>
          <div class="page-browser-images" use:loadVisibleThumbnails={{row,index}}>""")
replace('src/App.svelte',"""          </details>
        </section>
      {/each}
    </div>
  </dialog>
{/if}
{#if allOpen}""","""          </details>
          {/if}
        </section>
      {/each}
    </div>
  </dialog>
{/if}
{#if allOpen}""")

# The document view needs thumbnails and counts, while the single-page viewer
# still needs full-resolution result files and its persistent session manifest.
replace('bridge.py','def process(req,cache,render_cache=None):','def process(req,cache,render_cache=None,preview_output=None):')
replace('bridge.py',"""            raster=process({'op':'compare',**page_request,**setup,'locateChanges':True},
                           scratch,render_cache=cache)
            from numpy import asarray
            with Image.open(scratch/'result_0.png') as im:
                im.thumbnail((1000,760))
                src=png(asarray(im))""","""            thumbnails={}
            raster=process({'op':'compare',**page_request,**setup,'locateChanges':True},
                           scratch,render_cache=cache,preview_output=thumbnails)
            from numpy import asarray
            src=png(asarray(thumbnails[0]))""")
replace('bridge.py',"""            for i in range(len(setup['pairs'])):
                with Image.open(scratch/f'result_{i+1}.png') as im:
                    im.thumbnail((680,510))
                    hint=R12.removed_diagonals(asarray(im))
                    geometry.append('Znikające, zbiegające się przekątne' if hint>=4 else '')
                    previews.append(png(asarray(im)))""","""            for i in range(len(setup['pairs'])):
                image=asarray(thumbnails[i+1])
                hint=R12.removed_diagonals(image)
                geometry.append('Znikające, zbiegające się przekątne' if hint>=4 else '')
                previews.append(png(image))""")
replace('bridge.py',"""        for c in r.changes:
            c["impact"]=I13.classify(c)
            hint=R12.technical_hint(c)
            if hint:c["technical"]=hint
        Image.fromarray(r.image).save(cache/f'result_{i}.png');results.append(""","""        if preview_output is None:
            for c in r.changes:
                c["impact"]=I13.classify(c)
                hint=R12.technical_hint(c)
                if hint:c["technical"]=hint
            Image.fromarray(r.image).save(cache/f'result_{i}.png')
        elif i<=len(pairs):
            image=Image.fromarray(r.image)
            image.thumbnail((680,510) if i else (1000,760))
            preview_output[i]=image
        results.append(""")
replace('bridge.py',"""    data['identity']=I13.result_identity(data)""","""    if preview_output is not None:
        return data
    data['identity']=I13.result_identity(data)""")

replace('bridge.py','def process(req,cache,render_cache=None,preview_output=None):','def process(req,cache,render_cache=None,preview_output=None,prepared=None):')
replace('bridge.py',"""            detection=process({'op':'detect',**page_request},scratch,render_cache=cache) if not saved and options.get('autoViews',True) else {}""","""            prepared_sources={}
            detection=process({'op':'detect',**page_request},scratch,prepared=prepared_sources) if not saved and options.get('autoViews',True) else {}""")
replace('bridge.py',"""                           scratch,render_cache=cache,preview_output=thumbnails)""","""                           scratch,preview_output=thumbnails,prepared=prepared_sources)""")
replace('bridge.py',"""    docs,imgs=zip(*(S10.cached_render(d,s['dpi'],render_cache or cache) for d in specs));a,b=imgs""","""    if prepared is None:
        docs,imgs=zip(*(S10.cached_render(d,s['dpi'],render_cache or cache) for d in specs))
    else:
        key=tuple((d['path'],d.get('page',0),f,s['dpi']) for d,f in zip(specs,fingerprints))
        if key not in prepared:
            prepared[key]=tuple(zip(*(render(d,s['dpi']) for d in specs)))
        docs,imgs=prepared[key]
    a,b=imgs""")

replace('engine.py','    if proved is not None:return proved','''    if proved is not None:return proved
    if not allow_scale:
        from refine import near_exact_translation
        verified=near_exact_translation(a,b)
        if verified is not None:return verified''')
replace('engine.py','    a=a.copy(); b=b.copy()\n    if manual is not None:','    if manual is not None:')
replace('engine.py','''        aa=a.copy(); bb=b.copy()
        for x,y,u,v in mask_a: aa[y:v,x:u]=255''','''        aa=a.copy() if mask_a else a
        bb=b.copy() if mask_b else b
        for x,y,u,v in mask_a: aa[y:v,x:u]=255''')
replace('engine.py','''    ma=np.ones(a.shape,np.uint8); mb=np.ones(b.shape,np.uint8)
    for x1,y1,x2,y2 in mask_a: ma[y1:y2,x1:x2]=0
    for x1,y1,x2,y2 in mask_b: mb[y1:y2,x1:x2]=0
    ia=ink(A); ib=ink(B)
    ia &= cv2.warpAffine(ma,T,(shape[1],shape[0]),flags=cv2.INTER_NEAREST,borderValue=1); ib &= cv2.warpAffine(mb,M,(shape[1],shape[0]),flags=cv2.INTER_NEAREST,borderValue=1)''','''    ia=ink(A); ib=ink(B)
    for regions,source,matrix,target in ((mask_a,a,T,ia),(mask_b,b,M,ib)):
        if regions:
            mask=np.ones(source.shape,np.uint8)
            for x,y,u,v in regions:
                mask[y:v,x:u]=0
            target &= cv2.warpAffine(mask,matrix,(shape[1],shape[0]),flags=cv2.INTER_NEAREST,borderValue=1)''')
replace('src/App.svelte','  async function compareDocument(){\n    if(documentBusy','''  let stopDocument=$state(false);
  async function compareDocument(){
    if(documentBusy''')
replace('src/App.svelte','rememberSheet();documentBusy=true;', 'rememberSheet();stopDocument=false;documentBusy=true;')
replace('src/App.svelte','      for(const [index,pair] of matches.entries()){','      for(const [index,pair] of matches.entries()){\n        if(stopDocument)break;')
replace('src/App.svelte',"""      status=failed?`Ukończono ${matches.length-failed}/${matches.length} par. Sprawdź błędy przy arkuszach.`:`Porównano ${matches.length} par stron.`;""","""      const finished=Object.keys(documentResults).length;
      status=stopDocument&&finished<matches.length?`Zatrzymano po ${finished} z ${matches.length} par.`
        :failed?`Ukończono ${finished-failed}/${matches.length} par. Sprawdź błędy przy arkuszach.`:`Porównano ${matches.length} par stron.`;""")
replace('src/App.svelte',"""      <form method="dialog"><button disabled={documentBusy}>Zamknij · Esc</button></form>""","""      {#if documentBusy}<button disabled={stopDocument} onclick={()=>stopDocument=true}>
        {stopDocument?'Kończenie arkusza…':'Zatrzymaj po tym arkuszu'}
      </button>{/if}
      <form method="dialog"><button disabled={documentBusy}>Zamknij · Esc</button></form>""")

replace('vector_engine.py',"def compare_items(ia,ib,base,tol,name,notes=''):", """def cad_circle_pairs(a,b,tolerance):
    cell=max(tolerance,1e-8)
    def circles(items):
        return [(i,x['cad']) for i,x in enumerate(items) if 'diameter' in x.get('cad',{})]
    grid={}
    for j,c in circles(b):
        x,y=np.floor(np.asarray(c['center'])/cell).astype(int)
        grid.setdefault((c['layer'],x,y),[]).append((j,c))
    candidates,reverse={},{}
    for i,c in circles(a):
        x,y=np.floor(np.asarray(c['center'])/cell).astype(int)
        for dx in (-1,0,1):
            for dy in (-1,0,1):
                for j,d in grid.get((c['layer'],x+dx,y+dy),()):
                    if np.linalg.norm(np.asarray(c['center'])-d['center'])<=cell:
                        candidates.setdefault(i,[]).append(j)
                        reverse.setdefault(j,[]).append(i)
    return {i:js[0] for i,js in candidates.items() if len(js)==1 and len(reverse[js[0]])==1
            and abs(a[i]['cad']['diameter']-b[js[0]]['cad']['diameter'])>tolerance}


def compare_items(ia,ib,base,tol,name,notes='',cad_tol=None,cad_unit=''):""")
replace('vector_engine.py',"""        changes.append(dict(x=x,y=y,w=u-x,h=v-y,added=int(b is not None),removed=int(a is not None),type=kind,old=a['text'] if a else '',new=b['text'] if b else ''))""","""        change=dict(x=x,y=y,w=u-x,h=v-y,added=int(b is not None),removed=int(a is not None),
                    type=kind,old=a['text'] if a else '',new=b['text'] if b else '')
        if cad_tol is not None:
            change['cad']=[i.get('cad') if i else None for i in (a,b)]
            if kind=='Zmieniono średnicę okręgu':
                change['old'],change['new']=[f"Ø{i['cad']['diameter']:.6g} {cad_unit}" for i in (a,b)]
        changes.append(change)""")
replace('vector_engine.py',"""    moved={}; moved_used=set()""","""    edited=cad_circle_pairs(A,B,cad_tol) if cad_tol is not None else {}
    used.update(edited.values())
    moved={}; moved_used=set()""")
replace('vector_engine.py',"""if obj['kind'] in ('l','c'):ga.setdefault(sig(obj),[]).append(i)""","""if obj['kind'] in ('l','c') and i not in edited:ga.setdefault(sig(obj),[]).append(i)""")
replace('vector_engine.py',"""if obj['kind'] in ('l','c'):gb.setdefault(sig(obj),[]).append(j)""","""if obj['kind'] in ('l','c') and j not in used:gb.setdefault(sig(obj),[]).append(j)""")
replace('vector_engine.py',"""        if i in moved:
            record""","""        if i in edited:
            record(a,B[edited[i]],'Zmieniono średnicę okręgu')
        elif i in moved:
            record""")
replace('src/App.svelte',"""<b>{c.type}</b>{#if c.old||c.new}""","""<b>{c.type}</b>{#if c.cad}
  <small>{c.cad.map((item,i)=>item?`${i?'B':'A'} · ${item.type} · ${item.layer}`:'').filter(Boolean).join(' → ')}</small>
{/if}{#if c.old||c.new}""")

replace('src/App.svelte',"import { onMount } from 'svelte';","import { onMount, tick } from 'svelte';")
replace('src/App.svelte',"""  async function showRevisionDetail(a,b,row){""","""  let panelDetail=$state(null), categoryFilter=$state('Wszystkie');
  const revisionCategories=['Wszystkie','Geometria','Wymiary i opisy','BOM','Tabliczka'];
  let revisionPanelRows=$derived.by(()=>{
    if(!pageSuggestions)return [];
    return pageSuggestions.pairs.flatMap((pair,index)=>{
      const report=documentResults[index];
      if(!report||report.error)return [];
      const sheet=`A ${pair.a+1} / B ${pair.b+1}`;
      const rows=report.located.map((change,j)=>({category:'Wymiary i opisy',sheet,pair,change,
        text:`${change.category} · ${change.old||'—'} → ${change.new||'—'}`,id:`text-${index}-${j}`}));
      const graphics=report.results.slice(0,1+report.previews.length).flatMap((result,j)=>
        result.added||result.removed?[{category:'Geometria',sheet,
          text:j?(report.geometry[j-1]||report.names[j-1]||result.name):'Różnice na arkuszu',
          anchor:j?`revision-geometry-${index}-${j}`:`revision-output-${index}`,id:`geo-${index}-${j}`}]:[]);
      const metadata=report.annotations.flatMap((annotation,j)=>{
        if(annotation.fields)return [];
        const category=/tablicz|numer rysunku|^rewizja$|^materiał$|^skala$/i.test(annotation.field)?'Tabliczka':'Wymiary i opisy';
        return [{category,sheet,text:`${annotation.field} · ${annotation.old||'—'} → ${annotation.new||'—'}`,
                 anchor:`revision-metadata-${index}-${j}`,id:`meta-${index}-${j}`}];
      });
      const bom=report.annotations.filter(a=>a.fields);
      return [...rows,...graphics,...metadata,...(bom.length?[{category:'BOM',sheet,
               text:`Zestawienie części · ${bom.length} zmian`,anchor:`revision-bom-${index}`,id:`bom-${index}`}]:[])];
    });
  });
  async function openPanelRow(row){
    if(row.change){
      const succeeded=await showRevisionDetail(row.pair.a,row.pair.b,row.change,true);
      if(!succeeded)return;
      await tick();
      document.getElementById('revision-panel-detail')?.scrollIntoView({block:'start'});
    }else{
      if(importantOnly){importantOnly=false;await tick();}
      const item=document.getElementById(row.anchor);
      if(!item)return;
      if(item.tagName==='DETAILS')item.open=true;
      for(let node=item.parentElement?.closest('details');node;node=node.parentElement?.closest('details'))node.open=true;
      item.scrollIntoView({block:'start'});
    }
  }
  async function showRevisionDetail(a,b,row,inline=false){""")
replace('src/App.svelte',"""      revisionFocus={...entry,...data,key};
      return true;""","""      if(inline)panelDetail={...entry,...data,key};else revisionFocus={...entry,...data,key};
      return true;""")
replace('src/App.svelte',"""reportSelection={};reviewTarget=null;closeRevisionDetail();""","""reportSelection={};reviewTarget=null;panelDetail=null;categoryFilter='Wszystkie';closeRevisionDetail();""")
replace('src/App.svelte',"""    documentResults={};reportSelection={};""","""    documentResults={};reportSelection={};panelDetail=null;categoryFilter='Wszystkie';""")
replace('src/App.svelte',"""    <div class="page-browser-scroll" tabindex="0" role="region" aria-label="Przewijane strony rysunków">""","""    <div class="revision-browser-layout" class:has-revision-panel={revisionPanelRows.length>0}>
    {#if revisionPanelRows.length}
      <aside class="revision-change-panel" aria-label="Lista zmian rewizji">
        <b>Lista zmian</b>
        <label>Kategoria <select aria-label="Kategoria zmian" bind:value={categoryFilter}>
          {#each revisionCategories as category}
            <option value={category}>{category}</option>
          {/each}
        </select></label>
        <div class="revision-change-items">
          {#each revisionPanelRows.filter(r=>categoryFilter==='Wszystkie'||r.category===categoryFilter) as row (row.id)}
            <button disabled={revisionLoading||documentBusy} onclick={()=>openPanelRow(row)}>
              <small>{row.sheet} · {row.category}</small><span>{row.text}</span>
            </button>
          {:else}<p>Brak zmian w tej kategorii.</p>
          {/each}
        </div>
      </aside>
    {/if}
    <div class="page-browser-scroll" tabindex="0" role="region" aria-label="Przewijane strony rysunków">
      {#if panelDetail}
        <section class="page-browser-row revision-inline" id="revision-panel-detail">
          <div class="detail-toolbar">
            <b>{panelDetail.description}</b><span>A {panelDetail.docs[0].page+1} / B {panelDetail.docs[1].page+1}</span>
            <button onclick={()=>{
              const {key,images,...entry}=panelDetail;
              if(reportSelection[key])delete reportSelection[key];else reportSelection[key]=entry;
            }}>{reportSelection[panelDetail.key]?'Usuń z raportu PDF':'Dodaj do raportu PDF'}</button>
            <button onclick={()=>panelDetail=null}>Zamknij fragment</button>
          </div>
          <div class="page-browser-images">
            {#each panelDetail.images as src,j}<div class="page-browser-image">
              <img {src} alt={j?'Fragment nowej rewizji':'Fragment starej rewizji'}/>
            </div>{/each}
          </div>
        </section>
      {/if}""")
replace('src/App.svelte',"""            <details class="metadata" open>
              <summary>Wynik""","""            <details class="metadata" id={'revision-output-'+index} open>
              <summary>Wynik""")
replace('src/App.svelte',"""<details><summary>{report.geometry[j-1]||`Pokaż różnice rzutu ${j}`}</summary>""","""<details id={`revision-geometry-${index}-${j}`}><summary>{report.geometry[j-1]||`Pokaż różnice rzutu ${j}`}</summary>""")
replace('src/App.svelte',"""                <details><summary>Dane techniczne i zestawienie części</summary>""","""                <details><summary>Dane techniczne i zestawienie części</summary>
                  {#if report.annotations.some(a=>a.fields)}
                    <details id={'revision-bom-'+index}><summary>Pozycje zestawienia</summary>
                      <table class="revision-bom-table"><thead><tr><th>Pozycja</th><th>Status</th><th>Stara rewizja</th><th>Nowa rewizja</th></tr></thead>
                        <tbody>{#each report.annotations.filter(a=>a.fields) as part}
                          <tr><td>{part.field}</td><td>{part.status}</td><td>{part.old||'—'}</td><td>{part.new||'—'}</td></tr>
                        {/each}</tbody>
                      </table>
                    </details>
                  {/if}""")
replace('src/App.svelte',"""                  {#each report.annotations.filter(row=>!row.fields) as row}
                    {#if !importantOnly||!row.field.includes('tabliczce')}
                      <p><b>{row.field}</b> {row.old||'—'} → {row.new||'—'}</p>
                    {/if}
                  {/each}""","""                  {#each report.annotations as row,j}
                    {#if !row.fields&&(!importantOnly||!row.field.includes('tabliczce')||categoryFilter==='Tabliczka')}
                      <p id={`revision-metadata-${index}-${j}`}><b>{row.field}</b> {row.old||'—'} → {row.new||'—'}</p>
                    {/if}
                  {/each}""")
replace('src/App.svelte',"""    </div>
  </dialog>
{/if}
{#if allOpen}""","""    </div>
    </div>
  </dialog>
{/if}
{#if allOpen}""")
with Path('src/style.css').open('a',encoding='utf-8') as f:
    f.write("""
.revision-browser-layout{display:grid;grid-template-columns:minmax(0,1fr);flex:1;min-height:0}
.revision-browser-layout.has-revision-panel{grid-template-columns:minmax(200px,285px) minmax(0,1fr);gap:10px}
.revision-change-panel{border:1px solid var(--line);border-radius:8px;display:flex;flex-direction:column;gap:8px;min-height:0;padding:10px}
.revision-change-panel label{display:flex;gap:6px;align-items:center}
.revision-change-items{display:grid;gap:5px;align-content:start;overflow:auto}
.revision-change-items button{display:grid;gap:3px;text-align:left;padding:7px;overflow-wrap:anywhere}
.revision-change-items small{color:var(--muted)}
.revision-inline{min-height:0}
.revision-bom-table{width:100%;border-collapse:collapse;overflow-wrap:anywhere}
.revision-bom-table th,.revision-bom-table td{text-align:left;vertical-align:top;padding:6px;border-bottom:1px solid var(--line)}
@media(max-width:740px){.revision-browser-layout.has-revision-panel{grid-template-columns:minmax(0,1fr);grid-template-rows:minmax(100px,28vh) minmax(0,1fr)}}
""")

replace('src/App.svelte',"""  let stopDocument=$state(false);
  async function compareDocument(){""","""  let stopDocument=$state(false), pairingDraft=$state(null), pagePairVersion=$state(0);
  let documentOptions=null;
  function comparisonOptions(){
    return {settings:$state.snapshot(settings),detailed:detailedPages};
  }
  async function compareDocumentPair(pair,options){
    try{
      const specs=[pair.a,pair.b].map((page,i)=>({
        path:docs[i].path,fingerprint:docs[i].fingerprint,page
      }));
      const viewSetup=sheetSetups[sheetKey(pair.a,pair.b)];
      return await call('compare_page',{docs:specs,...options,viewSetup:viewSetup?$state.snapshot(viewSetup):null});
    }catch(e){
      return {error:String(e)};
    }
  }
  function editPagePair(row){
    const unset=row.items[0].side===0?[row.items[0].page,pageSuggestions.unmatchedB[0]??0]
                                    :[pageSuggestions.unmatchedA[0]??0,row.items[0].page];
    pairingDraft=row.p?{a:row.p.a,b:row.p.b,original:row.p}:{a:unset[0],b:unset[1]};
  }
  function replacePagePairs(nextPairs){
    const previous=pageSuggestions.pairs;
    const saved=new Map(previous.map((pair,i)=>[sheetKey(pair.a,pair.b),documentResults[i]]));
    const remaining=new Set(nextPairs.map(pair=>sheetKey(pair.a,pair.b)));
    const out={};
    nextPairs.forEach((pair,i)=>{
      const result=saved.get(sheetKey(pair.a,pair.b));
      if(result)out[i]=result;
    });
    reportSelection=Object.fromEntries(Object.entries(reportSelection).filter(([,entry])=>
      remaining.has(sheetKey(entry.docs[0].page,entry.docs[1].page))));
    documentResults=out;panelDetail=null;
    pageSuggestions={...pageSuggestions,pairs:nextPairs,
      unmatchedA:docs[0].pages.map((_,i)=>i).filter(i=>!nextPairs.some(p=>p.a===i)),
      unmatchedB:docs[1].pages.map((_,i)=>i).filter(i=>!nextPairs.some(p=>p.b===i)),
      movedViews:pageSuggestions.movedViews?.filter(p=>!remaining.has(sheetKey(p.a,p.b)))||[]};
    browserGeneration++;pagePairVersion++;pageThumbs={};pageThumbErrors={};
  }
  async function confirmPagePair(){
    if(!pairingDraft||documentBusy||revisionLoading)return;
    const {a,b,original}=pairingDraft;
    const pair={a,b,basis:'Dopasowano ręcznie',quality:1};
    const next=pageSuggestions.pairs.filter(p=>p.a!==a&&p.b!==b&&(p.a!==original?.a||p.b!==original?.b));
    next.push(pair);
    next.sort((x,y)=>x.a-y.a);
    const index=next.indexOf(pair);
    pairingDraft=null;
    replacePagePairs(next);
    if(documentResults[index]&&!documentResults[index].error){status='Zapisano ręczne dopasowanie.';return;}
    documentBusy=true;stopDocument=false;error='';
    status=`Porównywanie pary A ${a+1} / B ${b+1}…`;
    try{
      documentResults[index]=await compareDocumentPair(pair,documentOptions||comparisonOptions());
      status=documentResults[index].error?'Porównanie tej pary nie powiodło się.':
        `Porównano parę A ${a+1} / B ${b+1}.`;
    }finally{documentBusy=false;}
  }
  function unpairPages(pair){
    if(documentBusy||revisionLoading)return;
    replacePagePairs(pageSuggestions.pairs.filter(p=>p.a!==pair.a||p.b!==pair.b));
    status=`Rozłączono A ${pair.a+1} i B ${pair.b+1}.`;
  }
  async function compareDocument(){""")
replace('src/App.svelte',"""    const settingsSnapshot=$state.snapshot(settings);
    const sources=docs.map(d=>({path:d.path,fingerprint:d.fingerprint}));
    try{
      const matches=$state.snapshot(pageSuggestions.pairs);""","""    documentOptions=comparisonOptions();
    try{
      const matches=$state.snapshot(pageSuggestions.pairs);""")
replace('src/App.svelte',"""        try{
          const specs=[{...sources[0],page:pair.a},{...sources[1],page:pair.b}];
          const viewSetup=sheetSetups[sheetKey(pair.a,pair.b)];
          documentResults[index]=await call('compare_page',{docs:specs,settings:settingsSnapshot,detailed:detailedPages,
                                                            viewSetup:viewSetup?$state.snapshot(viewSetup):null});
        }catch(e){
          documentResults[index]={error:String(e)};
        }""","""        documentResults[index]=await compareDocumentPair(pair,documentOptions);""")
replace('src/App.svelte',"""  function closePageBrowser(){
    pageBrowser=false;
    browserGeneration++;""","""  function closePageBrowser(){
    pageBrowser=false;
    pairingDraft=null;
    browserGeneration++;""")
replace('src/App.svelte',"""closePageBrowser();scaledViews=[];documentResults={};""","""closePageBrowser();scaledViews=[];documentResults={};documentOptions=null;""")
replace('src/App.svelte',"""const previous=pageSuggestions,overview=documentResults,thumbs=pageThumbs,setups=sheetSetups,selection=reportSelection;
    clearAreas();pageSuggestions=previous;documentResults=overview;pageThumbs=thumbs;
    sheetSetups=setups;reportSelection=selection;restoreSheet(p.a,p.b);""","""const previous=pageSuggestions,overview=documentResults,thumbs=pageThumbs,setups=sheetSetups,selection=reportSelection,options=documentOptions;
    clearAreas();pageSuggestions=previous;documentResults=overview;pageThumbs=thumbs;
    sheetSetups=setups;reportSelection=selection;documentOptions=options;restoreSheet(p.a,p.b);""")
replace('src/App.svelte',"""    <div class="revision-source-labels"><span>A · {docs[0]?.name}</span><span>B · {docs[1]?.name}</span></div>""","""    <div class="revision-source-labels"><span>A · {docs[0]?.name}</span><span>B · {docs[1]?.name}</span></div>
    {#if pairingDraft}
      <form class="page-pair-editor" onsubmit={e=>{e.preventDefault();confirmPagePair();}}>
        <label>Strona A <select aria-label="Strona A do pary" bind:value={pairingDraft.a} disabled={documentBusy}>
          {#each docs[0].pages as label,i}<option value={i}>{label}</option>{/each}
        </select></label>
        <label>Strona B <select aria-label="Strona B do pary" bind:value={pairingDraft.b} disabled={documentBusy}>
          {#each docs[1].pages as label,i}<option value={i}>{label}</option>{/each}
        </select></label>
        <button class="primary" disabled={documentBusy}>Zapisz parę i porównaj</button>
        <button type="button" onclick={()=>pairingDraft=null}>Anuluj</button>
        {#if pageSuggestions.pairs.some(p=>(p.a===pairingDraft.a||p.b===pairingDraft.b)&&(p.a!==pairingDraft.a||p.b!==pairingDraft.b))}
          <small>Zastąpi poprzednie pary wybranych stron.</small>
        {/if}
      </form>
    {/if}""")
replace('src/App.svelte',"""      {#each pageRows as row,index (index)}
        <section class="page-browser-row" id={'revision-page-'+index}>""","""      {#each pageRows as row,index (pagePairVersion+'-'+index)}
        <section class="page-browser-row" id={'revision-page-'+index}>""")
replace('src/App.svelte',"""            <button disabled={busy||documentBusy} onclick={()=>choosePageRow(row)}>{row.p?'Otwórz parę do analizy':'Otwórz stronę'}</button>""","""            <button disabled={busy||documentBusy||revisionLoading} onclick={()=>editPagePair(row)}>{row.p?'Zmień dopasowanie':'Dopasuj stronę'}</button>
            {#if row.p}<button disabled={busy||documentBusy||revisionLoading} onclick={()=>unpairPages(row.p)}>Rozłącz</button>{/if}
            <button disabled={busy||documentBusy} onclick={()=>choosePageRow(row)}>{row.p?'Otwórz parę do analizy':'Otwórz stronę'}</button>""")
with Path('src/style.css').open('a',encoding='utf-8') as f:
    f.write('\n.page-pair-editor{display:flex;flex-wrap:wrap;align-items:center;gap:8px;padding:8px;border:1px solid var(--line);border-radius:8px}.page-pair-editor small{color:var(--muted)}\n')
replace('src/App.svelte',"""    const previous=pageSuggestions,overview=documentResults,thumbs=pageThumbs;
    await load(side,docs[side].path,page);
    pageSuggestions=previous;documentResults=overview;pageThumbs=thumbs;""","""    rememberSheet();
    const previous=pageSuggestions,overview=documentResults,thumbs=pageThumbs,
          setups=sheetSetups,selection=reportSelection,options=documentOptions;
    await load(side,docs[side].path,page);
    pageSuggestions=previous;documentResults=overview;pageThumbs=thumbs;
    sheetSetups=setups;reportSelection=selection;documentOptions=options;
    restoreSheet(docs[0].page,docs[1].page);""")
